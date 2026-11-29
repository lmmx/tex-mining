"""Deterministic anchor & readability-bottleneck miner for contextual marginalia / asides.

Identifies candidate locations where a reader is most likely to benefit from
marginalia or an inline aside — without spending LLM tokens on scanning the
whole document:
  1. Long symbol-recall gaps (symbol reappears many paragraphs after last use)
  2. Novel-symbol bursts (>= 3 new symbols introduced in a single paragraph)
  3. High-complexity display equations
  4. High math-to-prose notation density spikes
  5. Potential notation overloading / scope-shift boundaries
  6. Structural pivots (Theorem/Definition/Lemma/Remark/dense inferential leaps)
"""

from __future__ import annotations

import math
import re
from typing import Any

from tex_mining.schemas import AnchorCandidate, DocumentCatalog

_PIVOT_RE = re.compile(
    r"\b(?:theorem|lemma|proposition|corollary|definition|remark|axiom|conjecture|"
    r"therefore|hence|consequently|it\s+follows\s+that|equivalently|observe\s+that|"
    r"crucially|in\s+contrast|conversely)\b",
    re.IGNORECASE,
)


def mine_anchors(
    catalog: DocumentCatalog,
    *,
    recall_gap_paras: int = 8,
    novel_burst_threshold: int = 3,
    complexity_threshold: float = 12.0,
    words_per_aside: int = 350,
    min_score: float = 2.0,
) -> dict[str, Any]:
    """Deterministically rank candidate anchor points for marginalia/asides.

    Returns a dict with:
      - recommended_budget: suggested maximum number of asides for the document
      - min_para_spacing: recommended minimum paragraph spacing between asides
      - candidates: ranked list of AnchorCandidate dicts
    """
    expr_by_id = {e.expr_id: e for e in catalog.expressions}
    sym_by_id = {s.symbol_id: s for s in catalog.symbols}
    sec_title = {s.section_id: s.title for s in catalog.sections}

    # Track last-seen paragraph index and first-seen status per free symbol as we scan linearly
    last_seen_para: dict[str, int] = {}
    first_seen_para: dict[str, int] = {}
    candidates: list[AnchorCandidate] = []

    for para in catalog.paragraphs:
        para_exprs = [expr_by_id[eid] for eid in para.math_ids if eid in expr_by_id]
        free_syms: list[str] = []
        for ex in para_exprs:
            for sid in ex.symbol_ids:
                if sid not in ex.bound_symbol_ids and sid not in free_syms:
                    free_syms.append(sid)

        signals: list[str] = []
        suggested_kinds: list[str] = []
        score = 0.0
        recalled: list[dict[str, Any]] = []
        novel: list[str] = []

        for sid in free_syms:
            srec = sym_by_id.get(sid)
            if srec is None or srec.only_bound:
                continue
            if sid not in first_seen_para:
                first_seen_para[sid] = para.para_index
                novel.append(sid)
            else:
                gap = para.para_index - last_seen_para[sid]
                if gap >= recall_gap_paras:
                    def_sec = ""
                    if srec.best_definition_para_id:
                        for p in catalog.paragraphs:
                            if p.para_id == srec.best_definition_para_id:
                                def_sec = sec_title.get(p.section_id, p.section_id)
                                break
                    recalled.append(
                        {
                            "symbol_id": sid,
                            "canonical_tex": srec.canonical_tex,
                            "gap_paras": gap,
                            "first_para_index": first_seen_para[sid],
                            "defined_in_section": def_sec,
                        }
                    )
            last_seen_para[sid] = para.para_index

        # Signal 1: Long recall gap
        if recalled:
            max_gap = max(r["gap_paras"] for r in recalled)
            score += min(4.5, 1.8 + 0.1 * max_gap + 0.5 * (len(recalled) - 1))
            signals.append(f"long_recall_gap(count={len(recalled)},max_gap={max_gap})")
            suggested_kinds.append("recall")

        # Signal 2: Novel-symbol burst
        if len(novel) >= novel_burst_threshold:
            score += min(4.0, 1.5 + 0.6 * (len(novel) - novel_burst_threshold + 1))
            signals.append(f"novel_symbol_burst(count={len(novel)})")
            suggested_kinds.append("formal-unpack")

        # Signal 3: High-complexity display equation
        max_complexity = max((e.complexity_score for e in para_exprs if e.display), default=0.0)
        if max_complexity >= complexity_threshold:
            score += min(4.0, 1.5 + (max_complexity - complexity_threshold) * 0.15)
            signals.append(f"high_equation_complexity(max={max_complexity})")
            suggested_kinds.extend(["intuition", "formal-unpack"])

        # Signal 4: Notation density spike
        total_sym_hits = sum(len(e.symbol_ids) for e in para_exprs)
        if para.word_count >= 10 and total_sym_hits >= 5:
            density = total_sym_hits / max(1, para.word_count)
            if density >= 0.18:
                score += min(2.5, 1.2 + density * 3.0)
                signals.append(f"notation_density_spike(ratio={density:.2f})")
                suggested_kinds.append("intuition")

        # Signal 5: Overloading boundary
        overloaded_here = [sid for sid in free_syms if sid in sym_by_id and sym_by_id[sid].overloading_suspect]
        if overloaded_here:
            score += 2.0
            signals.append(f"overloading_boundary(count={len(overloaded_here)})")
            suggested_kinds.append("caveat")

        # Signal 6: Structural/inferential pivot paired with math
        if para_exprs and _PIVOT_RE.search(para.text):
            score += 1.0
            signals.append("structural_or_inferential_pivot")
            suggested_kinds.append("bridge")

        if score >= min_score:
            # Deduplicate suggested_kinds preserving order
            dedup_kinds: list[str] = []
            for k in suggested_kinds:
                if k not in dedup_kinds:
                    dedup_kinds.append(k)
            excerpt = para.text if len(para.text) <= 280 else para.text[:277].rstrip() + "..."
            candidates.append(
                AnchorCandidate(
                    anchor_id=f"anc_{para.para_id}",
                    para_id=para.para_id,
                    para_index=para.para_index,
                    section_id=para.section_id,
                    heading_path=list(para.heading_path),
                    line_start=para.line_start,
                    line_end=para.line_end,
                    score=round(score, 2),
                    signals=signals,
                    suggested_aside_kinds=dedup_kinds or ["intuition"],
                    recalled_symbols=recalled,
                    novel_symbols=novel,
                    expr_ids=list(para.math_ids),
                    excerpt=excerpt,
                )
            )

    candidates.sort(key=lambda c: (-c.score, c.para_index))
    budget = max(1, math.ceil(max(1, catalog.total_words) / max(100, words_per_aside)))

    return {
        "source_path": catalog.source_path,
        "total_words": catalog.total_words,
        "recommended_budget": budget,
        "min_para_spacing": 2,
        "candidate_count": len(candidates),
        "candidates": [c.__dict__ for c in candidates],
    }
