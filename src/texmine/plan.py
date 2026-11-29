"""Turn a catalogue into annotation jobs, and jobs into self-contained prompts.

Policy (deterministic; see docs/design.md §4):

* families that resolve to builtins → no job
* families whose content hash is already in ``glossary.json`` → no job (idempotent reruns)
* ambiguity ≥ ``isolate_at`` → one family per job (*isolated*: send to a fresh context)
* the rest → batched by section of first use, ≤ ``batch_size`` items, ≤ ``budget`` chars
* stage 2: equations (display spans, and dense inline spans) batched per section. Their
  prompts embed the stage-1 glosses, so they must run after ``merge`` of stage 1.
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
from importlib import resources

from .document import render_placeholders

PROMPT_VERSION = "1"
STAGE_PREFIX = {1: "F", 2: "E", 3: "T", 4: "D"}
GLOSS_MAX = 90
INTENT_MAX = 220
EQ_GLOSS_MAX = 180


# ------------------------------------------------------------------ evidence selection

def _render(cat: dict, sentence_idx: int) -> str:
    spans = {s["id"]: s["tex"] for s in cat["spans"]}
    return render_placeholders(cat["sentences"][sentence_idx]["text"], spans)


def _sec_label(cat: dict, idx: int) -> str:
    s = cat["sections"][idx]
    return f"§{idx} " + (s["title"] if s["title"] else "(preamble)")


def family_item(cat: dict, f: dict, max_defs: int = 3, max_ctx: int = 4, budget: int = 1800) -> dict:
    """The evidence an annotator needs for one family, KWIC-style and budgeted."""
    span_by_id = {s["id"]: s for s in cat["spans"]}
    seen: set[int] = set()
    defs, ctx = [], []
    used = 0
    for d in f["definitions"]:
        si = d["sentence"]
        lead = span_by_id[d["span"]].get("lead_in")
        if si in seen or len(defs) >= max_defs:
            continue
        seen.add(si)
        text = (_render(cat, lead) + " " if lead is not None else "") + _render(cat, si)
        line = f"[{d['span']} · {_sec_label(cat, cat['sentences'][si]['section'])} · {d['pattern']}] {text}"
        used += len(line)
        defs.append(line)
    # spread remaining contexts across sections: first unseen sentence per section, then more
    by_sec: dict[int, list[str]] = {}
    for sid in f["spans"]:
        sp = span_by_id[sid]
        si = sp.get("sentence")
        if si is None or si in seen:
            continue
        by_sec.setdefault(sp["section"], []).append(sid)
    rounds = 0
    while len(ctx) < max_ctx and used < budget and any(by_sec.values()) and rounds < 10:
        rounds += 1
        for sec in sorted(by_sec):
            if not by_sec[sec] or len(ctx) >= max_ctx:
                continue
            sid = by_sec[sec].pop(0)
            sp = span_by_id[sid]
            si = sp["sentence"]
            if si in seen:
                continue
            seen.add(si)
            lead = sp.get("lead_in")
            text = (_render(cat, lead) + " " if lead is not None else "") + _render(cat, si)
            if len(text) > 400:
                text = text[:400] + " …"
            line = f"[{sid} · {_sec_label(cat, sp['section'])}] {text}"
            used += len(line)
            ctx.append(line)
    item = {
        "key": f["key"],
        "category": f["category"],
        "occurrences": f["count"],
        "variants": list(f["variants"])[:8],
        "sections": [_sec_label(cat, s) for s in f["sections"]],
        "definitions": defs,
        "contexts": ctx,
        "appears_with": f["cooccurs"][:6],
    }
    if f.get("sup_roles"):
        item["superscript_roles"] = f["sup_roles"]
    if f["collisions"]:
        item["same_letter_other_fonts"] = f["collisions"]
    if f["decorates"]:
        item["decorates"] = f["decorates"]
    if f["builtin"]:
        item["standard_meaning"] = f["builtin"]
    if f["flags"]:
        item["flags"] = f["flags"]
    return item


def equation_item(cat: dict, sp: dict) -> dict:
    subs = [cat["subexprs"][x] for x in sp.get("subexprs", [])]
    fams = []
    for oid in sp.get("occurrences", []):
        o = cat["occurrences"][oid]
        if o["category"] != "operator" and not o["in_script"] and o["family"] not in fams:
            fams.append(o["family"])
    item = {
        "span": sp["id"],
        "tex": " ".join(sp["tex"].split()),
        "kind": sp["kind"],
        "section": _sec_label(cat, sp["section"]),
        "symbols": fams,
        "subexpressions": [{"id": x["id"], "kind": x["kind"], "tex": " ".join(x["tex"].split())}
                           for x in subs if len(x["tex"]) >= 5][:10],
    }
    si = sp.get("sentence")
    if si is not None:
        lead = sp.get("lead_in")
        text = _render(cat, si)
        if lead is not None:
            text = _render(cat, lead) + " " + text
        nxt = si + 1
        if nxt < len(cat["sentences"]) and cat["sentences"][nxt]["block"] <= cat["sentences"][si]["block"] + 1:
            text += " " + _render(cat, nxt)
        item["context"] = text[:900]
    return item


def _wants_equation_gloss(sp: dict) -> bool:
    if "error" in sp or sp.get("defines_only"):
        return False
    if sp["kind"] == "display":
        return True
    return sp.get("n_symbols", 0) >= 3 or bool(sp.get("subexprs"))


# ------------------------------------------------------------------ planning

def _hash(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def load_glossary(wd: str) -> dict:
    p = os.path.join(wd, "glossary.json")
    if not os.path.exists(p):
        return {"families": {}, "equations": {}, "subexprs": {}}
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def plan(cat: dict, wd: str, batch_size: int = 8, budget: int = 9000, isolate_at: int = 2,
         eq_batch_size: int = 6, stages: tuple[int, ...] = (1, 2), force: bool = False,
         grouping: str = "cooccur", aside_budget: int | None = None) -> list[dict]:
    from .anchors import cluster_cooccurring_families

    gl = load_glossary(wd)
    have = {k: v.get("hash") for k, v in gl.get("families", {}).items()}
    jobs: list[dict] = []

    if 1 in stages:
        fams = [f for f in cat["families"].values() if f["needs_llm"]]
        fams = [f for f in fams if force or have.get(f["key"]) != f["hash"]]
        span_sec = {s["id"]: s["section"] for s in cat["spans"]}
        solo = [f for f in fams if f["ambiguity"] >= isolate_at]
        rest = [f for f in fams if f["ambiguity"] < isolate_at]
        n = 0
        for f in solo:
            n += 1
            item = family_item(cat, f, max_defs=5, max_ctx=8, budget=4000)
            jobs.append({"id": f"F{n:03d}", "stage": 1, "kind": "families", "isolated": True,
                         "section": span_sec[f["first_span"]], "items": [item]})

        groups: list[tuple[int, list[dict]]] = []
        if grouping == "cooccur":
            clustered = cluster_cooccurring_families(
                cat,
                keys=[f["key"] for f in rest],
                max_batch_size=batch_size,
                isolate_ambiguity=isolate_at + 100,  # solo already separated above
            )
            for key_grp in clustered["batches"]:
                grp_fams = [cat["families"][k] for k in key_grp]
                groups.append((span_sec[grp_fams[0]["first_span"]], grp_fams))
        else:
            by_sec: dict[int, list[dict]] = {}
            for f in rest:
                by_sec.setdefault(span_sec[f["first_span"]], []).append(f)
            for sec in sorted(by_sec):
                groups.append((sec, by_sec[sec]))

        for sec, grp_fams in groups:
            batch, size = [], 0
            for f in grp_fams:
                item = family_item(cat, f)
                isz = len(json.dumps(item, ensure_ascii=False))
                if batch and (len(batch) >= batch_size or size + isz > budget):
                    n += 1
                    jobs.append({"id": f"F{n:03d}", "stage": 1, "kind": "families", "isolated": False,
                                 "section": sec, "items": batch})
                    batch, size = [], 0
                batch.append(item)
                size += isz
            if batch:
                n += 1
                jobs.append({"id": f"F{n:03d}", "stage": 1, "kind": "families", "isolated": False,
                             "section": sec, "items": batch})

    if 2 in stages:
        have_eq = {v.get("tex_hash") for v in gl.get("equations", {}).values()}
        eqs = [s for s in cat["spans"] if _wants_equation_gloss(s)]
        eqs = [s for s in eqs if force or _hash([s["tex"], s["section"]]) not in have_eq]
        by_sec = {}
        for s in eqs:
            by_sec.setdefault(s["section"], []).append(s)
        n = 0
        for sec in sorted(by_sec):
            group = by_sec[sec]
            for i in range(0, len(group), eq_batch_size):
                n += 1
                items = [equation_item(cat, s) for s in group[i:i + eq_batch_size]]
                jobs.append({"id": f"E{n:03d}", "stage": 2, "kind": "equations", "isolated": False,
                             "section": sec, "items": items, "depends_on": "stage 1 merged"})

    if 3 in stages:  # marginalia triage (one holistic pass over ranked anchors)
        from .asides import triage_job
        t = triage_job(cat, budget=aside_budget)
        if t:
            jobs.append(t)
    if 4 in stages:  # one isolated draft per triaged anchor (needs stage 3 merged)
        from .asides import draft_jobs
        jobs.extend(draft_jobs(cat, gl))

    for j in jobs:
        j["prompt_version"] = PROMPT_VERSION
        j["hash"] = _hash([j["kind"], j["items"], PROMPT_VERSION])

    jd = os.path.join(wd, "jobs")
    os.makedirs(jd, exist_ok=True)
    os.makedirs(os.path.join(wd, "results"), exist_ok=True)
    for st in stages:  # replace only the planned stages' jobs; other stages' jobs stay
        for old in glob.glob(os.path.join(jd, f"{STAGE_PREFIX[st]}*.json")):
            os.remove(old)
    for j in jobs:
        with open(os.path.join(jd, f"{j['id']}.json"), "w", encoding="utf-8") as fh:
            json.dump(j, fh, ensure_ascii=False, indent=1)
    every = []
    for p in sorted(glob.glob(os.path.join(jd, "[FETD]*.json"))):
        with open(p, encoding="utf-8") as fh:
            every.append(json.load(fh))
    index = [{"id": j["id"], "stage": j["stage"], "kind": j["kind"], "isolated": j["isolated"],
              "items": len(j["items"]), "hash": j["hash"],
              "approx_prompt_tokens": len(render_prompt(cat, j, gl)) // 4} for j in every]
    with open(os.path.join(jd, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1)
    return jobs


# ------------------------------------------------------------------ prompts

def _template(name: str) -> str:
    return resources.files("texmine").joinpath("prompts", name).read_text(encoding="utf-8")


def doc_card_text(cat: dict) -> str:
    c = cat["card"]
    lines = [f"Title: {c['title']}", "Outline:"]
    lines += [f"  §{i + 1} {t.strip()}" for i, t in enumerate(c["outline"])]
    lines += ["Opening:", "  " + c["intro"]]
    return "\n".join(lines)


def render_prompt(cat: dict, job: dict, glossary: dict | None = None) -> str:
    if job["kind"] == "families":
        t = _template("families.md")
        items = job["items"]
    elif job["kind"] == "triage":
        t = _template("triage.md").replace("{{BUDGET}}", str(job["budget"])).replace(
            "{{SPACING}}", str(job["min_block_spacing"]))
        items = job["items"]
    elif job["kind"] == "aside":
        t = _template("aside.md")
        items = job["items"][0]
    else:
        t = _template("equations.md")
        fam_gl = (glossary or {}).get("families", {})
        items = []
        for it in job["items"]:
            it = dict(it)
            it["symbol_glosses"] = {k: _short_gloss(fam_gl.get(k)) for k in it["symbols"] if fam_gl.get(k)}
            items.append(it)
    sections = "\n".join(f"  §{s['index']} {s['title']}" for s in cat["sections"])
    return (t.replace("{{DOC_CARD}}", doc_card_text(cat))
             .replace("{{SECTIONS}}", sections)
             .replace("{{JOB_ID}}", job["id"])
             .replace("{{ISOLATION}}", "This job is ISOLATED: annotate only this symbol, and take extra care to separate senses." if job["isolated"] else "This job is a BATCH of symbols first used in the same section; they may inform each other.")
             .replace("{{GLOSS_MAX}}", str(GLOSS_MAX))
             .replace("{{INTENT_MAX}}", str(INTENT_MAX))
             .replace("{{EQ_GLOSS_MAX}}", str(EQ_GLOSS_MAX))
             .replace("{{ITEMS}}", json.dumps(items, ensure_ascii=False, indent=1)))


def _short_gloss(entry: dict | None) -> str:
    if not entry:
        return ""
    senses = entry.get("senses") or []
    return " | ".join(s.get("gloss", "") for s in senses) if senses else entry.get("gloss", "")
