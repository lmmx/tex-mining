"""Validate agent-written results and merge them into ``glossary.json``.

Validation errors are *actionable*: each names the job, the item, the field and a fix, so
an orchestrating agent can hand them straight back to the worker that produced the result.
"""

from __future__ import annotations

import datetime as _dt
import glob
import json
import os
import re

from .plan import EQ_GLOSS_MAX, GLOSS_MAX, INTENT_MAX, _hash, load_glossary
from .texparse import TexParseError, parse

SLOT = re.compile(r"\{(sub|sup|arg|base)(?:\.(\d+))?\}")


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of model output (tolerates ```json fences / chatter)."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if m:
        return json.loads(m.group(1))
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found")
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("unterminated JSON object")


def _check_tex(s: str) -> str | None:
    """Every ``$...$`` in ``s`` must be balanced and parse."""
    parts = re.split(r"(?<!\\)\$", s)
    if len(parts) % 2 == 0:
        return "unbalanced $ delimiters"
    for i in range(1, len(parts), 2):
        try:
            parse(parts[i])
        except TexParseError as e:
            return f"inline math ${parts[i]}$ does not parse: {e}"
    return None


class Report:
    def __init__(self) -> None:
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def err(self, job: str, item: str, field: str, msg: str) -> None:
        self.errors.append({"job": job, "item": item, "field": field, "message": msg})

    def warn(self, job: str, item: str, field: str, msg: str) -> None:
        self.warnings.append({"job": job, "item": item, "field": field, "message": msg})

    def ok(self) -> bool:
        return not self.errors


_TAUTOLOGY_RE = re.compile(
    r"^(?:the\s+)?(?:symbol|variable|parameter|quantity|term)\s+`?\$?\\?[A-Za-z0-9_{}^]+\$?`?\.?$",
    re.IGNORECASE,
)


def _text_field(rep: Report, job: str, key: str, field: str, val, limit: int, required: bool = True) -> None:
    if val is None or val == "":
        if required:
            rep.err(job, key, field, "missing; write a short phrase")
        return
    if not isinstance(val, str):
        rep.err(job, key, field, f"must be a string, got {type(val).__name__}")
        return
    if field.endswith("gloss") and _TAUTOLOGY_RE.match(val.strip()):
        rep.warn(job, key, field, f"circular/tautological gloss: {val!r}")
    if len(val) > 2 * limit:
        rep.err(job, key, field, f"{len(val)} chars, hard limit {2 * limit}; shorten to ≤ {limit}")
    elif len(val) > limit:
        rep.warn(job, key, field, f"{len(val)} chars exceeds soft limit {limit}")
    bad = _check_tex(val)
    if bad:
        rep.err(job, key, field, bad)


def validate_family_result(cat: dict, job: dict, res: dict, rep: Report) -> list[dict]:
    jid = job["id"]
    want = {it["key"]: it for it in job["items"]}
    got = res.get("items")
    if not isinstance(got, list):
        rep.err(jid, "*", "items", "top-level `items` must be a list")
        return []
    seen = set()
    out = []
    n_sections = len(cat["sections"])
    for it in got:
        e0 = len(rep.errors)
        key = it.get("key")
        if key not in want:
            rep.err(jid, str(key), "key", f"unknown key; expected one of {sorted(want)}")
            continue
        if key in seen:
            rep.err(jid, key, "key", "duplicate entry")
            continue
        seen.add(key)
        fam = cat["families"][key]
        senses = it.get("senses")
        if not isinstance(senses, list) or not senses:
            rep.err(jid, key, "senses", "must be a non-empty list")
            continue
        for k, s in enumerate(senses):
            f = f"senses[{k}]"
            _text_field(rep, jid, key, f + ".gloss", s.get("gloss"), GLOSS_MAX)
            _text_field(rep, jid, key, f + ".intent", s.get("intent"), INTENT_MAX)
            scope = s.get("scope", "all")
            if scope != "all":
                if not isinstance(scope, list) or not all(isinstance(x, int) for x in scope):
                    rep.err(jid, key, f + ".scope", 'must be "all" or a list of section indices')
                elif any(x < 0 or x >= n_sections for x in scope):
                    rep.err(jid, key, f + ".scope", f"section index out of range 0..{n_sections - 1}")
            da = s.get("defined_at")
            if da is not None and da not in fam["spans"]:
                rep.err(jid, key, f + ".defined_at", f"{da} is not a span containing {key}; use one of {fam['spans'][:6]} or null")
            tpl = s.get("template")
            if tpl:
                _text_field(rep, jid, key, f + ".template", tpl, GLOSS_MAX + 40, required=False)
                variants = list(fam["variants"])
                for m in SLOT.finditer(tpl):
                    slot = m.group(1)
                    if slot == "sub" and not any("_{" in v for v in variants):
                        rep.err(jid, key, f + ".template", "uses {sub} but no variant has a subscript")
                    if slot == "sup" and not fam.get("sup_roles"):
                        rep.err(jid, key, f + ".template", "uses {sup} but no variant has a superscript")
                    if slot == "arg" and not _has_arg(cat, key):
                        rep.err(jid, key, f + ".template", "uses {arg} but the symbol is never applied as f(x)")
        if len(senses) > 1 and sum(1 for s in senses if s.get("scope", "all") == "all") > 1:
            rep.err(jid, key, "senses", 'at most one sense may have scope "all" (the default)')
        var = it.get("variants") or {}
        if not isinstance(var, dict):
            rep.err(jid, key, "variants", "must be an object mapping variant TeX to a gloss")
            var = {}
        for v, g in var.items():
            if v not in fam["variants"]:
                rep.warn(jid, key, "variants", f"{v!r} is not a known variant of {key}; known: {list(fam['variants'])[:6]}")
            _text_field(rep, jid, key, f"variants[{v}]", g, GLOSS_MAX)
        conf = it.get("confidence", "medium")
        if conf not in ("high", "medium", "low"):
            rep.err(jid, key, "confidence", 'must be "high", "medium" or "low"')
        if len(rep.errors) == e0:  # merge only items that validated cleanly
            out.append({"key": key, "senses": senses, "variants": var, "confidence": conf})
    for k in want:
        if k not in seen:
            rep.err(jid, k, "key", "missing from result; every input item needs one entry")
    return out


def _has_arg(cat: dict, key: str) -> bool:
    return any(o["family"] == key and o.get("arg") for o in cat["occurrences"].values())


def validate_equation_result(cat: dict, job: dict, res: dict, rep: Report) -> list[dict]:
    jid = job["id"]
    want = {it["span"]: it for it in job["items"]}
    got = res.get("items")
    if not isinstance(got, list):
        rep.err(jid, "*", "items", "top-level `items` must be a list")
        return []
    out, seen = [], set()
    for it in got:
        e0 = len(rep.errors)
        sid = it.get("span")
        if sid not in want:
            rep.err(jid, str(sid), "span", f"unknown span; expected one of {sorted(want)}")
            continue
        if sid in seen:
            rep.err(jid, sid, "span", "duplicate entry")
            continue
        seen.add(sid)
        _text_field(rep, jid, sid, "gloss", it.get("gloss"), EQ_GLOSS_MAX)
        _text_field(rep, jid, sid, "intent", it.get("intent"), INTENT_MAX, required=False)
        subs = it.get("subexpressions") or {}
        if not isinstance(subs, dict):
            rep.err(jid, sid, "subexpressions", "must be an object {id: gloss}")
            subs = {}
        allowed = {x["id"] for x in want[sid]["subexpressions"]}
        for x, g in subs.items():
            if x not in allowed:
                rep.err(jid, sid, f"subexpressions[{x}]", f"unknown id; allowed: {sorted(allowed)}")
            _text_field(rep, jid, sid, f"subexpressions[{x}]", g, GLOSS_MAX)
        if len(rep.errors) == e0:
            out.append({"span": sid, "gloss": it.get("gloss"), "intent": it.get("intent"), "subexpressions": subs})
    for s in want:
        if s not in seen:
            rep.err(jid, s, "span", "missing from result")
    return out


def job_status(wd: str) -> list[dict]:
    rows = []
    for p in sorted(glob.glob(os.path.join(wd, "jobs", "[FETD]*.json"))):
        with open(p, encoding="utf-8") as fh:
            job = json.load(fh)
        rp = os.path.join(wd, "results", f"{job['id']}.json")
        rows.append({"id": job["id"], "stage": job["stage"], "isolated": job["isolated"],
                     "items": len(job["items"]), "result": os.path.exists(rp)})
    return rows


def merge(cat: dict, wd: str, strict: bool = False) -> tuple[dict, Report]:
    rep = Report()
    gl = load_glossary(wd)
    gl.setdefault("families", {})
    gl.setdefault("equations", {})
    gl.setdefault("subexprs", {})
    fams = cat["families"]
    gl.setdefault("asides", {})
    for p in sorted(glob.glob(os.path.join(wd, "jobs", "[FETD]*.json"))):
        with open(p, encoding="utf-8") as fh:
            job = json.load(fh)
        rp = os.path.join(wd, "results", f"{job['id']}.json")
        if not os.path.exists(rp):
            continue
        try:
            with open(rp, encoding="utf-8") as fh:
                raw = fh.read()
            res = extract_json(raw)
        except (ValueError, json.JSONDecodeError) as e:
            rep.err(job["id"], "*", "json", f"result is not valid JSON: {e}")
            continue
        if res.get("job") not in (None, job["id"]):
            rep.warn(job["id"], "*", "job", f"result claims job {res.get('job')!r}")
        if job["kind"] == "triage":
            from .asides import validate_triage
            t = validate_triage(job, res, rep)
            if t is not None:
                gl["triage"] = t
            continue
        if job["kind"] == "aside":
            from .asides import validate_aside
            a = validate_aside(cat, job, res, rep, _check_tex)
            if a is not None:
                a["source"] = job["id"]
                a["agent"] = res.get("agent")
                gl["asides"][a["anchor"]] = a
            continue
        if job["kind"] == "families":
            items = validate_family_result(cat, job, res, rep)
            for it in items:
                f = fams[it["key"]]
                gl["families"][it["key"]] = {
                    "id": f["id"], "hash": f["hash"], "senses": it["senses"], "variants": it["variants"],
                    "confidence": it["confidence"], "source": job["id"], "agent": res.get("agent"),
                }
        else:
            items = validate_equation_result(cat, job, res, rep)
            span_by_id = {s["id"]: s for s in cat["spans"]}
            for it in items:
                sp = span_by_id[it["span"]]
                gl["equations"][it["span"]] = {
                    "tex_hash": _hash([sp["tex"], sp["section"]]), "gloss": it["gloss"],
                    "intent": it["intent"], "source": job["id"], "agent": res.get("agent"),
                    "subexpressions": {x: {"gloss": g, "tex": cat["subexprs"][x]["tex"]}
                                       for x, g in it["subexpressions"].items() if x in cat["subexprs"]},
                }
    # deterministic entries: builtins (never sent to a model)
    for key, f in fams.items():
        if not f["needs_llm"] and f["builtin"] and key not in gl["families"]:
            gl["families"][key] = {"id": f["id"], "hash": f["hash"], "source": "builtin", "confidence": "high",
                                   "senses": [{"gloss": f["builtin"], "intent": "", "scope": "all"}], "variants": {}}
    gl["version"] = 1
    gl["doc_sha"] = cat["doc"]["sha"]
    gl["updated"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    if rep.ok() or not strict:
        with open(os.path.join(wd, "glossary.json"), "w", encoding="utf-8") as fh:
            json.dump(gl, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(wd, "merge-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"errors": rep.errors, "warnings": rep.warnings}, fh, ensure_ascii=False, indent=1)
    return gl, rep
