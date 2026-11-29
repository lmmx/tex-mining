"""Build the deterministic catalogue for a document (the MutaGReP "mining" phase).

Everything in ``catalog.json`` is computed without inference. The planner reads it to
decide what needs an LLM at all, and how to batch it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import asdict

from . import builtin, defmine
from .document import Document, load, prose_with_placeholders, render_placeholders, sentences
from .macros import define, table_summary
from .symbols import mine
from .texparse import TexParseError, canon, definitions, parse

CATALOG_VERSION = 1


def workdir(doc_path: str) -> str:
    d, f = os.path.split(os.path.abspath(doc_path))
    stem = os.path.splitext(f)[0]
    return os.path.join(d, ".texmine", stem)


def _sha(*parts: str) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()[:12]


def bare_letter(key: str) -> str:
    """``\\mathrm{E}`` → ``E``; ``\\hat{x}`` → ``x``; used for font-collision detection."""
    m = re.fullmatch(r"\\[A-Za-z]+\{(.+)\}", key)
    while m:
        key = m.group(1)
        m = re.fullmatch(r"\\[A-Za-z]+\{(.+)\}", key)
    return key


def build(doc: Document) -> dict:
    occ_counter, sub_counter = [0], [0]
    spans_out, occs, subs, errors = [], {}, {}, []

    # ------------------------------------------------------------ sentences (KWIC substrate)
    sent_rows: list[dict] = []
    span_sentence: dict[str, int] = {}
    block_ids = sorted({sp.block for sp in doc.spans} | set(range(len(doc.blocks))))
    for b in block_ids:
        if b >= len(doc.blocks):
            continue
        if doc.fmt == "md" and re.match(r"\s*#{1,6}\s", doc.block_text(b)):
            continue  # headings are structure (sections), not prose evidence
        text, _ = prose_with_placeholders(doc, b)
        if not text:
            continue
        sec = _block_section(doc, b)
        for s in sentences(text):
            idx = len(sent_rows)
            sent_rows.append({"id": idx, "block": b, "section": sec, "text": s})
            for m in re.finditer(r"⟦(s\d+)⟧", s):
                span_sentence.setdefault(m.group(1), idx)

    # ------------------------------------------------------------ per-span mining
    # user macros: site macros first, then document definitions in reading order, which persist
    # for the rest of the page (MathJax's reading, and KaTeX's with a shared macros object)
    table = dict(doc.macros)
    defined_in: dict[str, str] = {k: "site" for k in table}
    for sp in doc.spans:
        row = asdict(sp)
        row["sentence"] = span_sentence.get(sp.id)
        try:
            tree = parse(sp.tex, table)
        except TexParseError as e:
            row["error"] = str(e)
            errors.append({"span": sp.id, "line": sp.line, "message": str(e), "tex": sp.tex})
            spans_out.append(row)
            continue
        defs = definitions(tree)
        if defs:
            table = dict(table)
            took = [m.name for m in defs if define(table, m)]  # a \providecommand of a known name is a no-op
            defined_in.update({k: sp.id for k in took})
            row["defines"] = took
        o, x = mine(sp.id, sp.tex, tree, occ_counter, sub_counter, table)
        if defs and not o:
            row["defines_only"] = True  # a macro preamble: nothing to annotate or gloss
        row["occurrences"] = [q.id for q in o]
        row["subexprs"] = [q.id for q in x]
        top = [c for c in tree.children if c.kind != "space"]
        top_c = [canon(c) for c in top]
        main = [q for q in o if not q.in_script and q.category in ("identifier", "name", "label")]
        row["principal"] = main[0].family if len(main) == 1 else None
        if row["principal"] is None and main and main[0].arg is not None and top and top[0].start == main[0].start \
                and canon(top[-1]) in (")", "\\right)") or (top and top[-1].kind == "leftright" and main and main[0].arg is not None and len(top) == 2):
            row["principal"] = main[0].family  # the span is a single application f(x): it names f
        lhs = defmine.lhs_definition(top_c)
        row["lhs"] = None
        if lhs:
            i, score, rel = lhs
            lhs_end = top[i - 1].end
            lhs_occ = [q for q in main if q.end <= lhs_end and not q.is_bound]
            if len(lhs_occ) > 1 and lhs_occ[0].arg is not None:
                lhs_occ = lhs_occ[:1]  # E(f) = ...: the applied function is being defined
            if len(lhs_occ) == 1:
                row["lhs"] = {"family": lhs_occ[0].family, "rel": rel, "score": score}
                rhs = top[i + 1:]
                if rel in ("=", ":=", "\\coloneqq") and rhs and canon(rhs[0]) in ("(", "\\left(") or (
                        rhs and rhs[0].kind == "leftright"):
                    comps = [q.family for q in main if q.start >= rhs[0].start]
                    row["components"] = {"of": lhs_occ[0].family, "families": comps}
        row["n_symbols"] = len({q.family for q in main})
        spans_out.append(row)
        for q in o:
            occs[q.id] = asdict(q)
        for q in x:
            subs[q.id] = asdict(q)

    # ------------------------------------------------------------ families
    fam_occ: dict[str, list[dict]] = defaultdict(list)
    for q in occs.values():
        fam_occ[q["family"]].append(q)
    span_by_id = {s["id"]: s for s in spans_out}
    families: dict[str, dict] = {}
    order = sorted(fam_occ, key=lambda k: _first_pos(fam_occ[k], span_by_id))
    for n, key in enumerate(order, 1):
        lst = fam_occ[key]
        cat = lst[0]["category"]
        b = builtin.lookup(key)
        fspans = sorted({q["span"] for q in lst}, key=lambda s: span_by_id[s]["start"])
        sections = sorted({span_by_id[s]["section"] for s in fspans})
        variants = Counter(q["variant"] for q in lst)
        top_level = [q for q in lst if not q["in_script"]]
        bound_count = sum(1 for q in lst if q.get("is_bound"))
        only_bound = bound_count == len(lst) and bound_count > 0
        families[key] = {
            "id": f"f{n}",
            "key": key,
            "category": cat,
            "builtin": b[1] if b else None,
            "builtin_category": b[0] if b else None,
            "count": len(lst),
            "count_top": len(top_level),
            "bound_count": bound_count,
            "only_bound": only_bound,
            "variants": dict(variants.most_common()),
            "sup_roles": dict(Counter(q["sup_role"] for q in lst if q["sup_role"])),
            "spans": fspans,
            "first_span": fspans[0],
            "sections": sections,
            "decorates": lst[0].get("decorates"),
            "macros": sorted({q["macro"] for q in lst if q.get("macro")}),
            "definitions": [],
            "cooccurs": [],
            "collisions": [],
            "flags": [],
        }

    # co-occurrence (top-level symbols sharing a span)
    span_fams: dict[str, set[str]] = defaultdict(set)
    for q in occs.values():
        if q["category"] in ("identifier", "name", "label"):
            span_fams[q["span"]].add(q["family"])
    for key, f in families.items():
        c = Counter()
        for s in f["spans"]:
            for g in sorted(span_fams[s]):  # sorted: ties must not depend on PYTHONHASHSEED
                if g != key:
                    c[g] += 1
        f["cooccurs"] = [g for g, _ in c.most_common(8)]

    # definition candidates
    for sp in spans_out:
        si = sp.get("sentence")
        if si is None or "error" in sp:
            continue
        sent = sent_rows[si]["text"]
        if sent.strip() == f"⟦{sp['id']}⟧" and si > 0:
            # a display equation alone in its block: the lead-in sentence introduces it
            sp["lead_in"] = si - 1
            sent = sent_rows[si - 1]["text"].rstrip() + " " + sent
        if sp.get("principal") and sp["principal"] in families:
            sc = defmine.score_sentence(sent, sp["id"])
            if sc:
                families[sp["principal"]]["definitions"].append(
                    {"span": sp["id"], "sentence": si, "score": sc[0], "pattern": sc[1]})
        if sp.get("lhs") and sp["lhs"]["family"] in families:
            fam = sp["lhs"]["family"]
            score = sp["lhs"]["score"]
            sc = defmine.score_sentence(sent, sp["id"])
            if sc:
                score = min(1.0, score + 0.2)
            families[fam]["definitions"].append(
                {"span": sp["id"], "sentence": si, "score": round(score, 2), "pattern": f"math{sp['lhs']['rel']}"})
        comp = sp.get("components")
        if comp:
            for fam in comp["families"]:
                if fam in families:
                    families[fam]["definitions"].append(
                        {"span": sp["id"], "sentence": si, "score": 0.5, "pattern": f"component-of:{comp['of']}"})
    for f in families.values():
        f["definitions"].sort(key=lambda d: (-d["score"], span_by_id[d["span"]]["start"]))

    # font collisions: E vs \mathrm{E} vs \mathbf{E}
    groups: dict[str, list[str]] = defaultdict(list)
    for key, f in families.items():
        if f["category"] == "identifier" and not f["builtin"]:
            groups[bare_letter(key)].append(key)
    for _letter, keys in groups.items():
        if len(keys) > 1:
            for k in keys:
                families[k]["collisions"] = [x for x in keys if x != k]

    # flags + ambiguity
    for f in families.values():
        flags = f["flags"]
        strong = [d for d in f["definitions"] if d["score"] >= 0.6]
        def_secs = {sent_rows[d["sentence"]]["section"] for d in strong}
        if len(def_secs) > 1:
            flags.append("multi-section-definitions")
        if f["collisions"]:
            flags.append("font-collision")
        if len(f["variants"]) > 4:
            flags.append("many-variants")
        if f["only_bound"]:
            flags.append("bound-only")
        if f["category"] in ("identifier", "name") and not f["builtin"] and not f["definitions"] and not f["only_bound"]:
            flags.append("no-definition-found")
        if strong:
            first_def = min(span_by_id[d["span"]]["block"] for d in strong)
            first_use = span_by_id[f["first_span"]]["block"]
            # "display equation, then 'where x is …'" is the normal convention: allow one block
            if first_use + 1 < first_def:
                flags.append("used-before-defined")
        if "power?" in f["sup_roles"]:
            flags.append("ambiguous-superscript")
        amb = 0
        amb += 2 if "multi-section-definitions" in flags else 0
        amb += 1 if "font-collision" in flags else 0
        amb += 1 if "many-variants" in flags else 0
        amb += 1 if len(f["sections"]) >= 4 and f["count_top"] >= 8 else 0
        f["ambiguity"] = amb
        f["needs_llm"] = _needs_llm(f)

    # hashes (for caching): depend on identity + the evidence the annotator will see
    for f in families.values():
        ev = [sent_rows[d["sentence"]]["text"] for d in f["definitions"][:4]]
        ev += [sent_rows[span_by_id[s]["sentence"]]["text"] for s in f["spans"][:3]
               if span_by_id[s].get("sentence") is not None]
        f["hash"] = _sha(f["key"], json.dumps(sorted(f["variants"])), *ev)

    mentions = find_prose_mentions(doc, families)

    card = doc_card(doc, sent_rows)
    return {
        "version": CATALOG_VERSION,
        "doc": {"path": doc.path, "title": doc.title, "fmt": doc.fmt, "sha": _sha(doc.source)},
        "card": card,
        "sections": [asdict(s) for s in doc.sections],
        "sentences": sent_rows,
        "spans": spans_out,
        "occurrences": occs,
        "subexprs": subs,
        "families": families,
        "mentions": mentions,
        "macros": {k: {**v, "defined_in": defined_in.get(k)} for k, v in table_summary(table).items()},
        "errors": errors,
        "stats": {
            "spans": len(spans_out),
            "display": sum(1 for s in spans_out if s["kind"] == "display"),
            "families": len(families),
            "families_needing_llm": sum(1 for f in families.values() if f["needs_llm"]),
            "families_bound_only": sum(1 for f in families.values() if f["only_bound"]),
            "occurrences": len(occs),
            "subexprs": len(subs),
            "parse_errors": len(errors),
        },
    }


def _needs_llm(f: dict) -> bool:
    if f["category"] == "operator":
        return False  # builtins; redefinitions of operators are rare enough to leave to lint
    if f["category"] == "constant" and f["builtin"] and not f["definitions"]:
        return False
    if f["builtin"] and not f["definitions"]:
        return False
    if f.get("only_bound") and not any(d["score"] >= 0.7 for d in f["definitions"]):
        return False  # pure dummy index (\sum_{i=1}^n) with no explicit author definition
    return True


def _first_pos(lst: list[dict], span_by_id: dict) -> tuple[int, int]:
    return min((span_by_id[q["span"]]["start"], q["start"]) for q in lst)


def _block_section(doc: Document, b: int) -> int:
    start = doc.blocks[b][0]
    sec = 0
    for s in doc.sections:
        if s.start <= start:
            sec = s.index
    return sec


def doc_card(doc: Document, sent_rows: list[dict], intro_chars: int = 1200) -> dict:
    outline = [("  " * max(0, s.level - 1)) + s.title for s in doc.sections[1:]]
    intro, n = [], 0
    spans_by_id = {s.id: s.tex for s in doc.spans}
    for row in sent_rows:
        if row["section"] > 1:
            break  # the opening: preamble and first section only
        t = render_placeholders(row["text"], spans_by_id)
        if len(t) < 20 or re.fullmatch(r"\s*⟦s\d+⟧[\s.,;:]*", row["text"]):
            continue
        intro.append(t)
        n += len(t)
        if n > intro_chars:
            break
    return {"title": doc.title, "outline": outline, "intro": " ".join(intro)}


# ------------------------------------------------------------ prose mentions

_MENTION = re.compile(r"(?<![\w$\\⟦.'’-])([A-Z])(?![\w⟧'’-])(?!\.\s?[A-Z])")


def find_prose_mentions(doc: Document, families: dict) -> list[dict]:
    """Bare capital letters in prose that match roman/upright single-letter math symbols.

    "Let G be the graph thus constituted" where the math uses ``\\mathrm{G}``. The articles
    "A" and the pronoun "I" are accepted only in list/tuple contexts such as "(I, 0, 1)" or
    "I: idle state".
    """
    letters: dict[str, str] = {}
    for key, f in families.items():
        if f["category"] != "identifier" or f["builtin"]:
            continue
        if key not in f["variants"]:
            continue  # only ever written with scripts (B_1, B_2): a bare "B" in prose is something else
        m = re.fullmatch(r"\\(?:mathrm|mathsf|textrm|operatorname)\{([A-Z])\}", key)
        if m:
            letters[m.group(1)] = key
    for key, f in families.items():  # italic capitals only if no roman variant exists
        if f["category"] == "identifier" and re.fullmatch(r"[A-Z]", key) and key not in letters and key in f["variants"]:
            letters[key] = key
    if not letters:
        return []
    masked = [(s.start, s.end) for s in doc.spans]
    out = []
    for b, (s0, e0) in enumerate(doc.blocks):
        text = doc.source[s0:e0]
        if text.lstrip().startswith(("<figure", "<svg", "<img", "|")):
            continue
        for m in _MENTION.finditer(text):
            L = m.group(1)
            if L not in letters:
                continue
            pos = s0 + m.start(1)
            if any(a <= pos < z for a, z in masked):
                continue
            if _inside_tag(text, m.start(1)):
                continue
            before = text[max(0, m.start(1) - 3):m.start(1)]
            after = text[m.end(1):m.end(1) + 3]
            if L in ("A", "I"):
                if not (re.search(r"[(,]\s*$", before) and re.match(r"\s*[,)]", after)) and not re.match(r":\s", after):
                    continue
            if re.search(r"(^|[.!?]\s+|\n\s*)$", text[:m.start(1)]) and not re.match(r"\s*[,):]", after):
                continue  # sentence-initial capital: too risky
            out.append({"letter": L, "family": letters[L], "start": pos, "end": pos + 1, "block": b})
    return out


def _inside_tag(text: str, i: int) -> bool:
    lt = text.rfind("<", 0, i)
    gt = text.rfind(">", 0, i)
    return lt > gt


# ------------------------------------------------------------ IO

def scan(path: str, out_dir: str | None = None, **load_kw) -> tuple[dict, str]:
    doc = load(path, **load_kw)
    cat = build(doc)
    wd = out_dir or workdir(path)
    os.makedirs(wd, exist_ok=True)
    with open(os.path.join(wd, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump(cat, fh, ensure_ascii=False, indent=1)
    return cat, wd


def load_catalog(wd: str) -> dict:
    with open(os.path.join(wd, "catalog.json"), encoding="utf-8") as fh:
        return json.load(fh)
