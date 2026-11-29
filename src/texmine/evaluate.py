"""Measure annotation quality, deterministically.

Two layers:

1. **Grounding** (any document, no gold): for each gloss and intent, the share of its content
   words that occur somewhere in the document (prose or math). A word that occurs nowhere is
   *imported*. That's fine for standard vocabulary ("probability", "matrix") but is the signature
   of a hallucinated or textbook-imported gloss when it dominates. The least-grounded glosses are
   listed for review. This is a proxy, not a verdict: it flags; a reviewer decides.

2. **Gold** (when ``gold.json`` exists): checks written by someone who read the document:
   - ``senses``: the number of senses (the overloading test);
   - ``scopes``: which sections each sense covers;
   - ``defined_at``: acceptable definition spans (any-of);
   - ``must``: groups of alternatives (stems, matched at the start of a word), each needing at
     least one hit in what the symbol *is* (gloss, template, variants), never satisfied by the
     intent alone;
   - ``per_sense``: ``{scope, must}`` for overloaded symbols: the sense with exactly that scope must
     hit each group (catches readings swapped between sections);
   - ``must_not``: words that betray a wrong reading, checked against what the symbol *is* (gloss,
     template, variants), not its intent, which may name what it must not be confused with;
   - ``template_slots``: slots the template must use;
   - equations: ``must`` and ``must_not``;
   - ``coverage``: every family that needs inference must be annotated.

``texmine eval`` prints a report and exits non-zero when gold checks fail, so a committed gold
set is a regression test on *meaning*, not just on parsing.
"""

from __future__ import annotations

import functools
import json
import re

STOP = set("""a an the of to in on at by for from with without into onto over under between among and or nor
but if then else when while as is are was were be been being this that these those it its their there here
which who whom whose what where why how than so such not no any each every all some one two three first
second also only just more most less least very can may must should would could will shall do does did done
has have had per via its itself them they he she we you i our your his her about after before up down out
off again further once same other own both either neither whether because until since though although let""".split())


def _words(text: str) -> list[str]:
    text = re.sub(r"\$[^$]*\$", " ", text or "")  # inline math is checked separately
    # hyphenated compounds count as their parts: "spectral-gap" is grounded by "spectral gap"
    return [w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP]


def _stem(w: str) -> str:
    """Crude, but symmetric: a word and its inflections share a stem ("outcome"/"outcomes",
    "density"/"densities", "row"/"rows"), so a gloss isn't marked imported for a plural."""
    for suf in ("ations", "ation", "ings", "ing", "ies", "ied", "ed", "es", "s", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= (3 if suf == "s" else 4):
            w = w[: -len(suf)]
            break
    if len(w) >= 5 and w[-1] in "ey":
        w = w[:-1]
    return w


def doc_vocabulary(source: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z]{3,}", source.lower())}


def grounding(text: str, vocab: set[str]) -> tuple[float, list[str]]:
    ws = _words(text)
    if not ws:
        return 1.0, []
    imported = [w for w in ws if _stem(w) not in vocab]
    return 1 - len(imported) / len(ws), imported


def _hit(group: list[str], text: str) -> bool:
    """One alternative of the group starts a word of ``text``. Alternatives are stems ("probab",
    "vert"), so they match word *starts*, never word interiors: "inverted" must not satisfy "vert"."""
    t = text.lower()
    return any(re.search(r"(?<![a-z])" + re.escape(g.lower()), t) for g in group)


# a disclaimer names what the symbol is *not*: "(not the cost matrix $C$)", "not an eigenvalue;".
# Those words are removed before ``must``/``must_not`` read a gloss, so a disclaimer neither trips
# ``must_not`` nor satisfies ``must``. Only a parenthetical that opens with a negation, or a "not ..."
# run up to the next clause boundary, is removed; anything affirmed elsewhere is still read.
_NEGATED = re.compile(
    r"\((?:not|unlike|distinct from|rather than|as opposed to)\b[^)]*\)"
    r"|(?<![a-z])(?:not|never|unlike|distinct from|rather than|as opposed to)\b[^;,.)]*",
    re.I,
)


def _affirmed(text: str) -> str:
    return _NEGATED.sub(" ", text or "")


def evaluate(source: str, cat: dict, gl: dict, gold: dict | None = None) -> dict:
    vocab = doc_vocabulary(source)
    rows = []
    fams = gl.get("families", {})
    for key, e in fams.items():
        if e.get("source") == "builtin":
            continue
        for i, s in enumerate(e.get("senses", [])):
            for field in ("gloss", "intent"):
                g, imported = grounding(s.get(field, ""), vocab)
                rows.append({"item": f"{key} sense {i} {field}", "grounding": round(g, 2), "imported": imported})
    for sid, e in gl.get("equations", {}).items():
        for field in ("gloss", "intent"):
            g, imported = grounding(e.get(field) or "", vocab)
            rows.append({"item": f"{sid} {field}", "grounding": round(g, 2), "imported": imported})
    for aid, a in gl.get("asides", {}).items():
        g, imported = grounding(a.get("body", ""), vocab)
        rows.append({"item": f"aside {aid}", "grounding": round(g, 2), "imported": imported})
    mean = round(sum(r["grounding"] for r in rows) / len(rows), 3) if rows else None
    report = {"grounding_mean": mean, "least_grounded": sorted(rows, key=lambda r: r["grounding"])[:8],
              "coverage": None, "gold": None}
    need = [k for k, f in cat.get("families", {}).items() if f.get("needs_llm")]
    if need:
        report["coverage"] = round(sum(1 for k in need if k in fams) / len(need), 3)
    if gold:
        report["gold"] = _gold(cat, gl, gold)
    return report


def _scope(sc, occurs: set) -> list:
    if not isinstance(sc, list):
        return ["all"]
    return sorted(x for x in sc if x in occurs) if occurs else sorted(sc)


def _gold(cat: dict, gl: dict, gold: dict) -> dict:
    fails, passes = [], 0
    fams = gl.get("families", {})

    def check(cond: bool, msg: str) -> None:
        nonlocal passes
        if cond:
            passes += 1
        else:
            fails.append(msg)

    for key, g in gold.get("families", {}).items():
        e = fams.get(key)
        if e is None:
            fails.append(f"{key}: not annotated")
            continue
        senses = e.get("senses", [])
        # a scope is compared only over the sections where the symbol occurs: claiming a section
        # it never appears in changes no reading, so it is not a disagreement about meaning
        occurs = set((cat.get("families", {}).get(key) or {}).get("sections") or [])
        norm = functools.partial(_scope, occurs=occurs)

        if "senses" in g:
            check(len(senses) == g["senses"], f"{key}: {len(senses)} senses, gold says {g['senses']}")
        if "scopes" in g and len(senses) == len(g["scopes"]):
            got = sorted(norm(s.get("scope")) for s in senses)
            want = sorted(norm(x) for x in g["scopes"])
            check(got == want, f"{key}: scopes {got}, gold {want}")
        if "defined_at" in g:
            das = {s.get("defined_at") for s in senses}
            check(bool(das & set(g["defined_at"])), f"{key}: defined_at {sorted(map(str, das))} not in {g['defined_at']}")
        # what the symbol *is* lives in its gloss, template and variant glosses. ``must`` and
        # ``must_not`` are both checked there, not in the intent: a correct intent must not rescue a
        # wrong gloss ("the circle constant" for a stationary distribution), and an intent may
        # legitimately name the thing it must not be confused with ("distinct from the energy E")
        identity = " ".join(f"{s.get('gloss', '')} {s.get('template') or ''}" for s in senses)
        identity += " " + " ".join((e.get("variants") or {}).values())
        identity = _affirmed(identity)
        # a sense scoped only to sections where the symbol never occurs is dead: it is never shown,
        # yet it would count toward ``senses`` and carry a reading for ``must``
        if occurs:
            for i, s in enumerate(senses):
                sc = s.get("scope")
                if isinstance(sc, list):
                    check(any(x in occurs for x in sc), f"{key}: sense {i} is scoped {sc}, where {key} never occurs")
        for grp in g.get("must", []):
            check(_hit(grp, identity), f"{key}: none of {grp} in its gloss")
        # per-sense checks: the sense covering exactly this scope must say this. Pooled ``must`` and
        # sorted ``scopes`` cannot tell an overloaded symbol whose readings are swapped between sections
        for ps in g.get("per_sense", []):
            want = norm(ps.get("scope"))
            match = [s for s in senses if norm(s.get("scope")) == want]
            if not match:
                fails.append(f"{key}: no sense scoped {want}")
                continue
            text = _affirmed(" ".join(f"{s.get('gloss', '')} {s.get('template') or ''}" for s in match))
            for grp in ps.get("must", []):
                check(_hit(grp, text), f"{key}: the sense scoped {want} has none of {grp} in its gloss")
        for bad in g.get("must_not", []):
            check(bad.lower() not in identity.lower(), f"{key}: its gloss says {bad!r} (a wrong reading)")
        for slot in g.get("template_slots", []):
            check(any("{" + slot + "}" in (s.get("template") or "") for s in senses),
                  f"{key}: template does not use {{{slot}}}")
    for sid, g in gold.get("equations", {}).items():
        e = gl.get("equations", {}).get(sid)
        if e is None:
            fails.append(f"{sid}: equation not annotated")
            continue
        text = _affirmed(f"{e.get('gloss', '')} {e.get('intent', '')}")
        for grp in g.get("must", []):
            check(_hit(grp, text), f"{sid}: none of {grp} in its gloss")
        for bad in g.get("must_not", []):
            check(bad.lower() not in text.lower(), f"{sid}: contains {bad!r}")
    if "min_coverage" in gold:
        need = [k for k, f in cat.get("families", {}).items() if f.get("needs_llm")]
        cov = sum(1 for k in need if k in fams) / len(need) if need else 1.0
        check(cov >= gold["min_coverage"], f"coverage {cov:.2f} below {gold['min_coverage']}")
    return {"passed": passes, "failed": len(fails), "failures": fails}


def format_report(rep: dict) -> str:
    out = [f"grounding (share of gloss words found in the document): mean {rep['grounding_mean']}",
           f"coverage (families needing inference that are annotated): {rep['coverage']}",
           "least grounded (review these first):"]
    for r in rep["least_grounded"]:
        out.append(f"  {r['grounding']:.2f}  {r['item']}  imported: {', '.join(r['imported'][:6])}")
    if rep["gold"] is not None:
        g = rep["gold"]
        out.append(f"gold: {g['passed']} passed, {g['failed']} failed")
        out += [f"  FAIL {f}" for f in g["failures"]]
    return "\n".join(out)


def load_gold(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
