"""MutaGReP-style deterministic mathematical symbol miner.

Walks parsed document math spans + TeX ASTs to produce a canonical
DocumentCatalog containing:
- Canonical symbol records (with base symbol links, family, macro expansions)
- Bound vs. free variable tagging
- Definitional cue scoring for first-definition site identification
- Co-occurrence graph (for smart batching in planner.py)
- Overloading / scope-shift suspicion detection (for contextual isolation)
- Recall-gap metrics (for marginalia/recall anchor mining)
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from pathlib import Path

from tex_mining.doc_parser import ParsedDocument, parse_document
from tex_mining.schemas import (
    DocumentCatalog,
    ExpressionRecord,
    SubExpressionSpan,
    SymbolOccurrence,
    SymbolRecord,
    stable_hash,
)
from tex_mining.tex_ast import (
    AstNode,
    ast_stats,
    extract_subexpression_spans,
    normalize_tex_symbol,
    parse_tex_math,
    strip_katex_html_wrappers,
)

SCHEMA_VERSION = "0.1.0"

# Superscripts that typically create a distinct compound mathematical symbol
# (inverse, dual/Kleene star, transpose, adjoint, complement, order/index in parens)
_SEMANTIC_SUPERSCRIPTS = frozenset(
    {
        "*", "\\ast", "\\star", "\\top", "\\intercal", "\\dagger", "\\ddagger",
        "\\perp", "\\circ", "+", "-", "-1", "c", "T", "H", "0", "\\prime",
    }
)

# Bases where numeric superscripts represent distinct spaces (e.g. \mathbb{R}^n, L^2, C^1)
_SPACE_BASES = frozenset({"\\mathbb{R}", "\\mathbb{C}", "\\mathbb{Z}", "\\mathbb{N}", "\\mathbb{Q}", "L", "C", "H", "W", "S", "T"})

_DEF_CUE_PATTERNS: list[tuple[str, float, re.Pattern[str]]] = [
    ("let_clause", 2.2, re.compile(r"\blet\b", re.IGNORECASE)),
    ("define_verb", 2.5, re.compile(r"\b(?:defin(?:e[ds]?|ing|ition)|denot(?:e[ds]?|ing)|call(?:ed)?)\b", re.IGNORECASE)),
    ("where_clause", 1.8, re.compile(r"\bwhere\b", re.IGNORECASE)),
    ("represents", 2.0, re.compile(r"\b(?:represents?|stands?\s+for|is\s+the\s+set\s+of|we\s+write|be\s+(?:a|an|the))\b", re.IGNORECASE)),
    ("is_given_by", 1.4, re.compile(r"\b(?:is\s+given\s+by|is\s+defined\s+as|equals)\b", re.IGNORECASE)),
]


def make_symbol_id(canonical_tex: str) -> str:
    """Create a deterministic, human-readable, collision-free symbol ID."""
    slug = canonical_tex.replace("\\", "")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", slug).strip("_")
    if not slug:
        slug = "sym"
    slug = slug[:24]
    suffix = stable_hash(canonical_tex, length=4)
    return f"sym_{slug}_{suffix}"


def _extract_bound_vars(root: AstNode) -> set[str]:
    """Heuristically identify variable names bound inside an expression AST."""
    bound: set[str] = set()

    def _first_symbol_in(node: AstNode | None) -> str | None:
        if node is None:
            return None
        if node.kind == "symbol":
            return normalize_tex_symbol(node.raw)
        for ch in node.children:
            res = _first_symbol_in(ch)
            if res:
                return res
        return None

    def _walk(node: AstNode) -> None:
        # 1. Big operator with subscript: \sum_{i=1}^n, \prod_{k \in K}, \lim_{n \to \infty}
        if node.kind == "script":
            base = node.meta.get("base")
            sub = node.meta.get("sub")
            if isinstance(base, AstNode) and base.kind == "operator" and base.meta.get("role") == "big_op":
                if isinstance(sub, AstNode):
                    sym = _first_symbol_in(sub)
                    if sym:
                        bound.add(sym)

        # 2. Sequence patterns: \forall x, \exists y, \int ... dx, \{ x \in S \mid ... \}
        children = node.children
        for idx, ch in enumerate(children):
            # Quantifiers: \forall x, \exists y
            if ch.kind == "operator" and ch.meta.get("role") == "quantifier":
                if idx + 1 < len(children):
                    nxt = children[idx + 1]
                    if nxt.kind == "symbol":
                        bound.add(normalize_tex_symbol(nxt.raw))
                    elif nxt.kind == "script" and isinstance(nxt.meta.get("base"), AstNode):
                        b = nxt.meta["base"]
                        if b.kind == "symbol":
                            bound.add(normalize_tex_symbol(b.raw))

            # Differential dx or \mathrm{d}x when an integral appears in the AST
            if ch.kind == "symbol" and normalize_tex_symbol(ch.raw) in {"d", "\\mathrm{d}"}:
                if idx + 1 < len(children) and children[idx + 1].kind == "symbol":
                    if _has_integral(root):
                        bound.add(normalize_tex_symbol(children[idx + 1].raw))

            # Lambda calculus: \lambda x . ...
            if ch.kind == "symbol" and normalize_tex_symbol(ch.raw) == "\\lambda":
                if idx + 1 < len(children) and children[idx + 1].kind == "symbol":
                    bound.add(normalize_tex_symbol(children[idx + 1].raw))

            _walk(ch)

        # 3. Set-builder notation: \{ x \in S \mid ... \} or \{ x : ... \}
        if node.kind == "delimited" and node.meta.get("left") == "\\{":
            inner = [c for c in node.children if c.kind != "spacing"]
            has_bar = any(
                (c.kind == "operator" and c.value in {"|", ":", "\\mid"})
                for c in inner
            )
            if has_bar and inner and inner[0].kind == "symbol":
                bound.add(normalize_tex_symbol(inner[0].raw))

    _walk(root)
    return bound


def _has_integral(root: AstNode) -> bool:
    if root.kind == "operator" and root.value in {"\\int", "\\iint", "\\iiint", "\\oint"}:
        return True
    return any(_has_integral(ch) for ch in root.children)


def _should_treat_script_as_compound_symbol(base: AstNode, sub: AstNode | None, sup: AstNode | None) -> bool:
    """Decide whether base_{sub}^{sup} is a meaningful compound symbol vs. plain exponentiation."""
    if base.kind != "symbol":
        return False
    base_norm = normalize_tex_symbol(base.raw)
    if sub is not None:
        # Subscripted symbols like x_0, q_t, A_{ij}, \alpha_k are almost always distinct symbols
        sub_text = normalize_tex_symbol(sub.raw).strip("{}")
        # Skip huge expressions in subscript (e.g. a whole equation)
        if 0 < len(sub_text) <= 16 and "=" not in sub_text and "\\to" not in sub_text:
            if sup is None:
                return True
            sup_text = normalize_tex_symbol(sup.raw).strip("{}")
            if sup_text in _SEMANTIC_SUPERSCRIPTS or (sup_text.startswith("(") and sup_text.endswith(")")):
                return True
            return False
    if sup is not None and sub is None:
        sup_text = normalize_tex_symbol(sup.raw).strip("{}")
        if sup_text in _SEMANTIC_SUPERSCRIPTS:
            return True
        if sup_text.startswith("(") and sup_text.endswith(")") and len(sup_text) <= 8:
            return True
        if base_norm in _SPACE_BASES and len(sup_text) <= 6:
            return True
    return False


def _extract_symbols_from_ast(
    root: AstNode,
    *,
    macros: dict[str, str],
) -> list[dict[str, object]]:
    """Walk AST and extract symbol hits with exact offsets, family, base_symbol, and bound flag."""
    bound_vars = _extract_bound_vars(root)
    hits: list[dict[str, object]] = []

    def _walk(node: AstNode, inside_bigop_sub: bool = False) -> None:
        if node.kind in {"spacing", "number", "text"}:
            return

        if node.kind == "script":
            base = node.meta.get("base")
            sub = node.meta.get("sub")
            sup = node.meta.get("sup")

            # Big operator script (\sum_{i=1}^n): recurse into sub/sup, don't emit \sum as symbol
            if isinstance(base, AstNode) and base.kind == "operator" and base.meta.get("role") == "big_op":
                if isinstance(sub, AstNode):
                    _walk(sub, inside_bigop_sub=True)
                if isinstance(sup, AstNode):
                    _walk(sup, inside_bigop_sub=False)
                return

            if isinstance(base, AstNode) and _should_treat_script_as_compound_symbol(base, sub, sup):
                norm = normalize_tex_symbol(node.raw)
                base_norm = normalize_tex_symbol(base.raw)
                hits.append(
                    {
                        "canonical_tex": norm,
                        "raw": node.raw,
                        "start": node.start,
                        "end": node.end,
                        "family": "compound",
                        "base_symbol": base_norm,
                        "macro_expansion": macros.get(base_norm),
                        "is_bound": norm in bound_vars or (inside_bigop_sub and base_norm in bound_vars),
                    }
                )
                return

            # Plain power (e.g. x^2 or (a+b)^n): walk base and exponent separately
            if isinstance(base, AstNode):
                _walk(base, inside_bigop_sub=inside_bigop_sub)
            if isinstance(sub, AstNode):
                _walk(sub, inside_bigop_sub=inside_bigop_sub)
            if isinstance(sup, AstNode):
                _walk(sup, inside_bigop_sub=False)
            return

        if node.kind == "symbol":
            norm = normalize_tex_symbol(node.raw)
            # Skip differential marker 'd' / '\mathrm{d}' when part of integral differential
            if norm in {"d", "\\mathrm{d}"} and _has_integral(root):
                return
            fam = str(node.meta.get("family", "other"))
            base_sym = node.meta.get("base_symbol")
            base_str = normalize_tex_symbol(str(base_sym)) if base_sym else None
            if base_str == norm:
                base_str = None
            hits.append(
                {
                    "canonical_tex": norm,
                    "raw": node.raw,
                    "start": node.start,
                    "end": node.end,
                    "family": fam,
                    "base_symbol": base_str,
                    "macro_expansion": macros.get(norm),
                    "is_bound": norm in bound_vars or inside_bigop_sub,
                }
            )
            return

        for ch in node.children:
            _walk(ch, inside_bigop_sub=inside_bigop_sub)

    _walk(root)
    return hits


def _score_definition_cues(
    para_text: str,
    raw_tex: str,
    symbol_tex: str,
    *,
    is_first_occurrence: bool,
) -> tuple[float, list[str]]:
    """Score how likely an occurrence is the symbol's definition site."""
    score = 0.0
    cues: list[str] = []

    for cue_name, weight, pat in _DEF_CUE_PATTERNS:
        if pat.search(para_text):
            score += weight
            cues.append(cue_name)

    # Explicit definition operator in TeX (:=, \triangleq, \coloneqq, \equiv)
    if any(tok in raw_tex for tok in (":=", "\\triangleq", "\\coloneqq", "\\equiv")):
        # Stronger if symbol appears on the LHS (first third of expression)
        idx = raw_tex.find(symbol_tex)
        if idx != -1 and idx < max(12, len(raw_tex) // 2):
            score += 3.0
            cues.append("lhs_definition_op")
        else:
            score += 1.0
            cues.append("in_definition_eq")
    elif "=" in raw_tex:
        lhs = raw_tex.split("=", 1)[0].strip()
        if normalize_tex_symbol(lhs) == normalize_tex_symbol(symbol_tex):
            score += 2.2
            cues.append("lhs_equality")

    if is_first_occurrence:
        score += 1.0
        cues.append("first_occurrence")

    return round(score, 2), cues


def mine_parsed_document(parsed: ParsedDocument) -> DocumentCatalog:
    """Run deterministic TeX AST parsing and MutaGReP-style symbol mining on a ParsedDocument."""
    para_by_id = {p.para_id: p for p in parsed.paragraphs}

    expressions: list[ExpressionRecord] = []
    # symbol_id -> metadata & occurrences
    sym_meta: dict[str, dict[str, object]] = {}
    sym_occurrences: dict[str, list[SymbolOccurrence]] = defaultdict(list)
    cooccur_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    section_neighbors: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))

    for span in parsed.math_spans:
        clean_tex = strip_katex_html_wrappers(span.raw_tex)
        ast_root = parse_tex_math(clean_tex)
        node_count, max_depth, complexity = ast_stats(ast_root)
        raw_sub_spans = extract_subexpression_spans(span.expr_id, clean_tex, ast_root)
        hits = _extract_symbols_from_ast(ast_root, macros=parsed.macros)

        expr_sym_ids: list[str] = []
        expr_bound_ids: list[str] = []
        seen_in_expr: set[str] = set()

        para_text = para_by_id[span.para_id].text if span.para_id in para_by_id else ""

        for hit in hits:
            canon = str(hit["canonical_tex"])
            sym_id = make_symbol_id(canon)
            is_first = sym_id not in sym_meta
            if is_first:
                sym_meta[sym_id] = {
                    "canonical_tex": canon,
                    "base_symbol": hit["base_symbol"],
                    "family": hit["family"],
                    "macro_expansion": hit["macro_expansion"],
                }

            cue_score, cues = _score_definition_cues(
                para_text,
                clean_tex,
                canon,
                is_first_occurrence=is_first,
            )

            occ = SymbolOccurrence(
                symbol_id=sym_id,
                expr_id=span.expr_id,
                tex=str(hit["raw"]),
                start=int(hit["start"]),
                end=int(hit["end"]),
                para_id=span.para_id,
                para_index=span.para_index,
                section_id=span.section_id,
                display=span.display,
                is_bound=bool(hit["is_bound"]),
                definition_cue_score=cue_score,
                definition_cues=cues,
            )
            sym_occurrences[sym_id].append(occ)

            if sym_id not in seen_in_expr:
                seen_in_expr.add(sym_id)
                expr_sym_ids.append(sym_id)
            if occ.is_bound and sym_id not in expr_bound_ids:
                expr_bound_ids.append(sym_id)

        # Map symbols into each sub-expression span by offset containment
        sub_spans: list[SubExpressionSpan] = []
        for sp in raw_sub_spans:
            sp_start = int(sp["start"])
            sp_end = int(sp["end"])
            contained_syms: list[str] = []
            for hit in hits:
                hs, he = int(hit["start"]), int(hit["end"])
                if hs >= sp_start and he <= sp_end:
                    sid = make_symbol_id(str(hit["canonical_tex"]))
                    if sid not in contained_syms:
                        contained_syms.append(sid)
            sub_spans.append(
                SubExpressionSpan(
                    span_id=str(sp["span_id"]),
                    expr_id=span.expr_id,
                    parent_span_id=sp["parent_span_id"],  # type: ignore[arg-type]
                    kind=str(sp["kind"]),
                    tex=str(sp["tex"]),
                    start=sp_start,
                    end=sp_end,
                    depth=int(sp["depth"]),
                    symbol_ids=contained_syms,
                )
            )

        # Update co-occurrence graph across free symbols in this expression
        free_in_expr = [s for s in expr_sym_ids if s not in expr_bound_ids]
        for a in free_in_expr:
            for b in free_in_expr:
                if a != b:
                    cooccur_counts[a][b] += 1
                    section_neighbors[a][span.section_id].add(b)

        is_trivial = (not span.display) and len(hits) <= 1 and complexity <= 2.2
        expressions.append(
            ExpressionRecord(
                expr_id=span.expr_id,
                raw_tex=span.raw_tex,
                display=span.display,
                delimiter=span.delimiter,
                start=span.start,
                end=span.end,
                inner_start=span.inner_start,
                inner_end=span.inner_end,
                line_start=span.line_start,
                line_end=span.line_end,
                section_id=span.section_id,
                heading_path=list(span.heading_path),
                para_id=span.para_id,
                para_index=span.para_index,
                ast_node_count=node_count,
                ast_max_depth=max_depth,
                complexity_score=complexity,
                is_trivial_single_symbol=is_trivial,
                symbol_ids=expr_sym_ids,
                bound_symbol_ids=expr_bound_ids,
                sub_spans=sub_spans,
                content_hash=span.content_hash,
            )
        )

    # Also add paragraph-level co-occurrence for inline symbols appearing in the same paragraph
    for para in parsed.paragraphs:
        if len(para.math_ids) < 2:
            continue
        para_syms: list[str] = []
        expr_map = {e.expr_id: e for e in expressions}
        for mid in para.math_ids:
            ex = expr_map.get(mid)
            if ex:
                for sid in ex.symbol_ids:
                    if sid not in ex.bound_symbol_ids and sid not in para_syms:
                        para_syms.append(sid)
        for a in para_syms:
            for b in para_syms:
                if a != b:
                    cooccur_counts[a][b] += 1
                    section_neighbors[a][para.section_id].add(b)

    # Assemble canonical SymbolRecords
    symbols: list[SymbolRecord] = []
    for sym_id, meta in sym_meta.items():
        occs = sym_occurrences[sym_id]
        para_indices = [o.para_index for o in occs]
        sorted_paras = sorted(set(para_indices))
        max_gap = 0
        for prev_p, cur_p in zip(sorted_paras, sorted_paras[1:], strict=False):
            gap = cur_p - prev_p
            if gap > max_gap:
                max_gap = gap

        sections_present: list[str] = []
        for o in occs:
            if o.section_id not in sections_present:
                sections_present.append(o.section_id)

        best_def = max(occs, key=lambda o: (o.definition_cue_score, -o.para_index))
        bound_count = sum(1 for o in occs if o.is_bound)
        free_count = len(occs) - bound_count

        # Detect potential notation overloading across sections
        overloading_reasons: list[str] = []
        strong_def_sections = {
            o.section_id for o in occs if o.definition_cue_score >= 3.2 and not o.is_bound
        }
        if len(strong_def_sections) >= 2:
            overloading_reasons.append(
                f"multiple_definition_cues_across_sections:{','.join(sorted(strong_def_sections))}"
            )

        canon = str(meta["canonical_tex"])
        if len(sections_present) >= 2 and len(canon) <= 8 and free_count >= 2:
            sec_nbrs = section_neighbors.get(sym_id, {})
            rich_secs = [s for s in sections_present if len(sec_nbrs.get(s, set())) >= 2]
            if len(rich_secs) >= 2:
                first_nbrs = sec_nbrs[rich_secs[0]]
                for later_sec in rich_secs[1:]:
                    later_nbrs = sec_nbrs[later_sec]
                    union = first_nbrs | later_nbrs
                    jaccard = len(first_nbrs & later_nbrs) / len(union) if union else 1.0
                    if jaccard == 0.0:
                        overloading_reasons.append(
                            f"disjoint_cooccurrence_neighborhood:{rich_secs[0]}_vs_{later_sec}"
                        )
                        break

        top_cooccur = [
            k for k, _ in sorted(cooccur_counts.get(sym_id, {}).items(), key=lambda kv: (-kv[1], kv[0]))[:12]
        ]

        symbols.append(
            SymbolRecord(
                symbol_id=sym_id,
                canonical_tex=canon,
                base_symbol=meta["base_symbol"],  # type: ignore[arg-type]
                family=str(meta["family"]),
                macro_expansion=meta["macro_expansion"],  # type: ignore[arg-type]
                occurrence_count=len(occs),
                display_count=sum(1 for o in occs if o.display),
                inline_count=sum(1 for o in occs if not o.display),
                bound_count=bound_count,
                free_count=free_count,
                only_bound=(free_count == 0 and bound_count > 0),
                first_para_index=min(para_indices),
                last_para_index=max(para_indices),
                max_recall_gap_paras=max_gap,
                sections_present=sections_present,
                first_occurrence_expr_id=occs[0].expr_id,
                best_definition_expr_id=best_def.expr_id if best_def.definition_cue_score > 0 else None,
                best_definition_para_id=best_def.para_id if best_def.definition_cue_score > 0 else None,
                best_definition_score=best_def.definition_cue_score,
                cooccurring_symbols=top_cooccur,
                overloading_suspect=bool(overloading_reasons),
                overloading_reasons=overloading_reasons,
                occurrences=occs,
            )
        )

    # Stable ordering: first appearance order, then canonical_tex
    symbols.sort(key=lambda s: (s.first_para_index, s.first_occurrence_expr_id, s.canonical_tex))

    source_sha = hashlib.sha256(parsed.text.encode("utf-8")).hexdigest()
    total_words = sum(p.word_count for p in parsed.paragraphs)

    return DocumentCatalog(
        schema_version=SCHEMA_VERSION,
        source_path=parsed.source_path,
        source_format=parsed.source_format,
        source_sha256=source_sha,
        total_words=total_words,
        macros=parsed.macros,
        sections=parsed.sections,
        paragraphs=parsed.paragraphs,
        expressions=expressions,
        symbols=symbols,
    )


def mine_document(
    path: Path | str,
    *,
    source_format: str | None = None,
) -> DocumentCatalog:
    """Read a Markdown, HTML, or LaTeX file and produce its deterministic DocumentCatalog."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    parsed = parse_document(text, source_path=str(p), source_format=source_format)
    return mine_parsed_document(parsed)
