"""Marginalia: deterministic anchors → one triage pass → isolated drafts → validated asides.

Stage 3 (job ``T001``): one holistic triage over the ranked anchor candidates from
``anchors.mine_anchors``. The model picks which candidates deserve an aside, within the
density budget, and what kind. One pass, because "is this redundant with the author's
prose, or with another aside?" needs the whole candidate set at once.

Stage 4 (jobs ``D001…``): one **isolated** job per selected anchor. Each gets only its own
paragraph, the one before it, the symbol glosses in play, and the triage instruction.
Isolation prevents the samey phrasing and cross-talk that come from drafting ten asides
in one context.

Validation is deterministic: ``anchor_text`` must occur exactly once in the anchor block's
prose (outside math) so the renderer can attach to it; lengths, kinds, spacing and TeX are
checked.
"""

from __future__ import annotations

import re

from .anchors import mine_anchors
from .document import render_placeholders

KINDS = ("intuition", "formal-unpack", "recall", "bridge", "historical", "caveat")
PLACEMENTS = ("margin", "inline", "details")
TITLE_MAX = 60
BODY_MAX = 600


def block_prose(cat: dict, block: int) -> str:
    spans = {s["id"]: s["tex"] for s in cat["spans"]}
    return " ".join(render_placeholders(r["text"], spans) for r in cat["sentences"] if r["block"] == block)


def _families_in_block(cat: dict, block: int) -> list[str]:
    out = []
    for sp in cat["spans"]:
        if sp["block"] != block:
            continue
        for oid in sp.get("occurrences", []):
            o = cat["occurrences"][oid]
            if o["category"] in ("identifier", "name", "label") and not o["in_script"] and o["family"] not in out:
                out.append(o["family"])
    return out


def triage_job(cat: dict, budget: int | None = None, max_candidates: int = 20) -> dict | None:
    rep = mine_anchors(cat)
    cands = rep["candidates"][:max_candidates]
    if not cands:
        return None
    items = []
    for c in cands:
        items.append({
            "anchor": c["anchor_id"],
            "section": " › ".join(c.get("section_path") or []),
            "signals": c["signals"],
            "suggested_kinds": c["suggested_kinds"],
            "recalled": [r.get("family") for r in c.get("recalled", [])][:6],
            "paragraph": block_prose(cat, c["block"])[:900],
        })
    return {"id": "T001", "stage": 3, "kind": "triage", "isolated": True, "section": 0, "items": items,
            "budget": budget or rep["recommended_budget"], "min_block_spacing": rep["min_block_spacing"],
            "total_words": rep["total_words"], "blocks": {c["anchor_id"]: c["block"] for c in cands}}


def draft_jobs(cat: dict, glossary: dict) -> list[dict]:
    tri = glossary.get("triage") or {}
    picks = tri.get("selected") or []
    blocks = tri.get("blocks") or {}
    fam_gl = glossary.get("families", {})
    jobs = []
    for n, pick in enumerate(picks, 1):
        b = blocks.get(pick["anchor"])
        if b is None:
            continue
        prev_blocks = sorted({r["block"] for r in cat["sentences"] if r["block"] < b})
        prev = block_prose(cat, prev_blocks[-1])[-700:] if prev_blocks else ""
        fams = _families_in_block(cat, b)
        glosses = {}
        for k in fams:
            e = fam_gl.get(k)
            if e and e.get("source") != "builtin" and e.get("senses"):
                glosses[k] = e["senses"][0].get("gloss", "")
        jobs.append({"id": f"D{n:03d}", "stage": 4, "kind": "aside", "isolated": True,
                     "section": 0, "items": [{
                         "anchor": pick["anchor"], "block": b, "kind": pick.get("kind", "intuition"),
                         "placement": pick.get("placement", "margin"), "focus": pick.get("focus", ""),
                         "paragraph": block_prose(cat, b), "previous": prev, "symbol_glosses": glosses,
                     }]})
    return jobs


# ------------------------------------------------------------------ validation

def _prose_without_math(cat: dict, block: int) -> str:
    return " ".join(re.sub(r"⟦s\d+⟧", " ", r["text"]) for r in cat["sentences"] if r["block"] == block)


def validate_triage(job: dict, res: dict, rep) -> dict | None:
    jid = job["id"]
    sel = res.get("selected")
    if not isinstance(sel, list):
        rep.err(jid, "*", "selected", "must be a list of {anchor, kind, placement, focus}")
        return None
    known = {it["anchor"] for it in job["items"]}
    ok, seen_blocks = [], []
    for i, s in enumerate(sel):
        e0 = len(rep.errors)
        a = s.get("anchor")
        if a not in known:
            rep.err(jid, str(a), f"selected[{i}].anchor", f"unknown anchor; choose from {sorted(known)[:8]}")
        if s.get("kind") not in KINDS:
            rep.err(jid, str(a), f"selected[{i}].kind", f"must be one of {KINDS}")
        if s.get("placement", "margin") not in PLACEMENTS:
            rep.err(jid, str(a), f"selected[{i}].placement", f"must be one of {PLACEMENTS}")
        if not s.get("focus"):
            rep.err(jid, str(a), f"selected[{i}].focus", "say in one sentence what the aside should do for the reader")
        b = job["blocks"].get(a)
        if b is not None and any(abs(b - x) < job["min_block_spacing"] for x in seen_blocks):
            rep.warn(jid, str(a), f"selected[{i}]", f"closer than {job['min_block_spacing']} blocks to another aside")
        if len(rep.errors) == e0:
            ok.append(s)
            seen_blocks.append(b)
    if len(ok) > 2 * max(1, job["budget"]):
        rep.err(jid, "*", "selected", f"{len(ok)} asides for a budget of {job['budget']}: keep the best {job['budget']}")
    elif len(ok) > job["budget"]:
        rep.warn(jid, "*", "selected", f"{len(ok)} asides exceeds the budget of {job['budget']}")
    return {"selected": ok, "blocks": job["blocks"], "rationale": res.get("rationale", "")}


def validate_aside(cat: dict, job: dict, res: dict, rep, check_tex) -> dict | None:
    jid = job["id"]
    it = job["items"][0]
    e0 = len(rep.errors)
    title, body, anchor_text = res.get("title", ""), res.get("body"), res.get("anchor_text", "")
    if not body or not isinstance(body, str):
        rep.err(jid, it["anchor"], "body", "missing")
        return None
    if len(body) > 2 * BODY_MAX:
        rep.err(jid, it["anchor"], "body", f"{len(body)} chars; hard limit {2 * BODY_MAX}, aim for ≤ {BODY_MAX}")
    elif len(body) > BODY_MAX:
        rep.warn(jid, it["anchor"], "body", f"{len(body)} chars exceeds {BODY_MAX}")
    if title and len(title) > TITLE_MAX:
        rep.err(jid, it["anchor"], "title", f"≤ {TITLE_MAX} chars")
    for f, v in (("title", title), ("body", body)):
        bad = check_tex(v or "")
        if bad:
            rep.err(jid, it["anchor"], f, bad)
    if anchor_text:
        prose = _prose_without_math(cat, it["block"])
        n = prose.count(anchor_text)
        if n != 1:
            rep.err(jid, it["anchor"], "anchor_text",
                    f"must occur exactly once in the paragraph's prose (outside math); found {n}. "
                    "Copy 2–8 consecutive words verbatim, or use \"\" to attach to the whole paragraph")
    kind = res.get("kind", it["kind"])
    if kind not in KINDS:
        rep.err(jid, it["anchor"], "kind", f"must be one of {KINDS}")
    if len(rep.errors) > e0:
        return None
    return {"anchor": it["anchor"], "block": it["block"], "kind": kind, "placement": it["placement"],
            "title": title, "body": body, "anchor_text": anchor_text}
