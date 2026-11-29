"""MutaGReP-inspired annotation planner: smart batching + contextual isolation + idempotent resume.

Design principles:
- BATCH where shared context improves terminological consistency and saves tokens:
  co-occurring free symbols are clustered by co-occurrence graph into bounded batches.
- ISOLATE where context contamination or "lost in the middle" degrades quality:
  1. Symbols flagged as `overloading_suspect` get isolated per-section verification packets.
  2. Complex / display expressions get 1-expression isolated packets seeded ONLY with
     their local prose window and resolved constituent symbol glosses (no full-doc stuffing).
  3. Marginalia/asides split into a single cheap holistic triage packet (enforcing density
     budget) followed by isolated per-aside drafting packets.
- IDEMPOTENT: Every packet carries a deterministic `content_hash`. Existing JSONL entries
  matching `(target_id, content_hash)` are automatically skipped on re-runs.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from tex_mining.anchors import mine_anchors
from tex_mining.schemas import DocumentCatalog, ParagraphInfo, SymbolRecord, WorkPacket, stable_hash


def _paragraph_window(
    paragraphs: list[ParagraphInfo],
    center_index: int,
    *,
    before: int = 1,
    after: int = 1,
    max_chars: int = 1800,
) -> list[dict[str, Any]]:
    lo = max(0, center_index - before)
    hi = min(len(paragraphs) - 1, center_index + after)
    out: list[dict[str, Any]] = []
    budget = max_chars
    for idx in range(lo, hi + 1):
        p = paragraphs[idx]
        text = p.text
        if len(text) > budget and budget > 120:
            text = text[: budget - 3].rstrip() + "..."
        budget = max(0, budget - len(text))
        out.append(
            {
                "para_id": p.para_id,
                "para_index": p.para_index,
                "heading_path": p.heading_path,
                "is_target": idx == center_index,
                "text": text,
            }
        )
        if budget <= 0:
            break
    return out


def _cluster_symbols_by_cooccurrence(
    symbols: list[SymbolRecord],
    *,
    max_batch_size: int = 10,
) -> list[list[SymbolRecord]]:
    """Greedily cluster co-occurring symbols so related notation is annotated together."""
    by_id = {s.symbol_id: s for s in symbols}
    remaining = [s.symbol_id for s in symbols]
    remaining_set = set(remaining)
    batches: list[list[SymbolRecord]] = []

    while remaining:
        seed_id = remaining[0]
        if seed_id not in remaining_set:
            remaining.pop(0)
            continue
        batch_ids = [seed_id]
        remaining_set.remove(seed_id)
        frontier = list(by_id[seed_id].cooccurring_symbols)

        while len(batch_ids) < max_batch_size and frontier:
            nxt = frontier.pop(0)
            if nxt in remaining_set:
                batch_ids.append(nxt)
                remaining_set.remove(nxt)
                for nb in by_id[nxt].cooccurring_symbols:
                    if nb in remaining_set and nb not in frontier:
                        frontier.append(nb)

        # Fill remaining slots from same section if batch is tiny (avoid wasteful 1-symbol calls for non-isolated symbols)
        seed_sec = by_id[seed_id].sections_present[0] if by_id[seed_id].sections_present else ""
        if len(batch_ids) < max(3, max_batch_size // 2):
            for cand_id in list(remaining):
                if len(batch_ids) >= max_batch_size:
                    break
                if cand_id in remaining_set:
                    cand_secs = by_id[cand_id].sections_present
                    if cand_secs and cand_secs[0] == seed_sec:
                        batch_ids.append(cand_id)
                        remaining_set.remove(cand_id)

        batches.append([by_id[sid] for sid in batch_ids])
        remaining = [sid for sid in remaining if sid in remaining_set]

    return batches


def plan_symbol_packets(
    catalog: DocumentCatalog,
    *,
    existing_annotations: list[dict[str, Any]] | None = None,
    max_batch_size: int = 10,
    include_bound_only: bool = False,
    context_chars_per_symbol: int = 700,
) -> list[WorkPacket]:
    """Build Pass 1 symbol annotation packets (batched for normal symbols, isolated for overloaded)."""
    done_hashes: dict[str, str] = {}
    for rec in existing_annotations or []:
        if rec.get("kind") == "symbol" and rec.get("symbol_id"):
            done_hashes[str(rec["symbol_id"])] = str(rec.get("content_hash", ""))

    para_by_id = {p.para_id: p for p in catalog.paragraphs}
    sec_by_id = {s.section_id: s for s in catalog.sections}

    normal_syms: list[SymbolRecord] = []
    isolated_syms: list[SymbolRecord] = []

    for sym in catalog.symbols:
        if sym.only_bound and not include_bound_only:
            continue
        if sym.overloading_suspect:
            isolated_syms.append(sym)
        else:
            normal_syms.append(sym)

    packets: list[WorkPacket] = []

    # 1. Isolated packets for overloading suspects (prevent cross-section conflation)
    for sym in isolated_syms:
        section_excerpts: list[dict[str, Any]] = []
        seen_secs: set[str] = set()
        for occ in sym.occurrences:
            if occ.section_id in seen_secs:
                continue
            seen_secs.add(occ.section_id)
            p = para_by_id.get(occ.para_id)
            sec = sec_by_id.get(occ.section_id)
            section_excerpts.append(
                {
                    "section_id": occ.section_id,
                    "heading_path": sec.heading_path if sec else [],
                    "para_id": occ.para_id,
                    "expr_id": occ.expr_id,
                    "definition_cues": occ.definition_cues,
                    "context": (p.text[:context_chars_per_symbol] if p else ""),
                }
            )
        chash = stable_hash(
            sym.symbol_id,
            sym.canonical_tex,
            *[f"{e['section_id']}:{e['context']}" for e in section_excerpts],
        )
        if done_hashes.get(sym.symbol_id) == chash:
            continue
        payload = {
            "symbol_id": sym.symbol_id,
            "canonical_tex": sym.canonical_tex,
            "base_symbol": sym.base_symbol,
            "family": sym.family,
            "macro_expansion": sym.macro_expansion,
            "occurrence_count": sym.occurrence_count,
            "overloading_reasons": sym.overloading_reasons,
            "section_excerpts": section_excerpts,
        }
        est = sum(len(e["context"]) for e in section_excerpts) + 300
        packets.append(
            WorkPacket(
                packet_id=f"pkt_sym_iso_{sym.symbol_id}",
                packet_type="symbol_isolated",
                isolated=True,
                isolation_reason="potential_notation_overloading",
                content_hash=chash,
                target_ids=[sym.symbol_id],
                estimated_chars=est,
                payload=payload,
            )
        )

    # 2. Co-occurrence-clustered batches for standard symbols
    batches = _cluster_symbols_by_cooccurrence(normal_syms, max_batch_size=max_batch_size)
    for bidx, batch in enumerate(batches, start=1):
        items: list[dict[str, Any]] = []
        hash_parts: list[str] = []
        for sym in batch:
            def_para_id = sym.best_definition_para_id or (sym.occurrences[0].para_id if sym.occurrences else "")
            p = para_by_id.get(def_para_id)
            win = (
                _paragraph_window(catalog.paragraphs, p.para_index, before=1, after=0, max_chars=context_chars_per_symbol)
                if p
                else []
            )
            sym_hash = stable_hash(
                sym.symbol_id,
                sym.canonical_tex,
                *[w["text"] for w in win],
            )
            if done_hashes.get(sym.symbol_id) == sym_hash:
                continue
            hash_parts.append(sym_hash)
            items.append(
                {
                    "symbol_id": sym.symbol_id,
                    "canonical_tex": sym.canonical_tex,
                    "base_symbol": sym.base_symbol,
                    "family": sym.family,
                    "macro_expansion": sym.macro_expansion,
                    "occurrence_count": sym.occurrence_count,
                    "sections_present": sym.sections_present,
                    "best_definition_para_id": def_para_id,
                    "content_hash": sym_hash,
                    "context_window": win,
                }
            )
        if not items:
            continue
        batch_hash = stable_hash(*hash_parts)
        est = sum(sum(len(w["text"]) for w in it["context_window"]) + 180 for it in items)
        packets.append(
            WorkPacket(
                packet_id=f"pkt_sym_batch_{bidx:03d}",
                packet_type="symbol_batch",
                isolated=False,
                isolation_reason=None,
                content_hash=batch_hash,
                target_ids=[it["symbol_id"] for it in items],
                estimated_chars=est,
                payload={"symbols": items},
            )
        )

    return packets


def plan_expression_packets(
    catalog: DocumentCatalog,
    *,
    existing_annotations: list[dict[str, Any]] | None = None,
    min_inline_complexity: float = 4.0,
    context_before: int = 2,
    context_after: int = 1,
) -> list[WorkPacket]:
    """Build Pass 2 contextually isolated expression/equation packets.

    Each packet contains:
    - The target expression's raw TeX + hierarchical sub-expression spans
    - ONLY the resolved Pass 1 glosses for symbols appearing in this expression
    - A bounded local prose window around the expression
    """
    sym_glosses: dict[str, dict[str, Any]] = {}
    done_expr_hashes: dict[str, str] = {}
    for rec in existing_annotations or []:
        if rec.get("kind") == "symbol" and rec.get("symbol_id"):
            sym_glosses[str(rec["symbol_id"])] = {
                "symbol_id": rec["symbol_id"],
                "canonical_tex": rec.get("canonical_tex", ""),
                "short_gloss": rec.get("short_gloss", ""),
                "global_role": rec.get("global_role", ""),
                "scope_overrides": rec.get("scope_overrides", []),
            }
        elif rec.get("kind") == "expression" and rec.get("expr_id"):
            done_expr_hashes[str(rec["expr_id"])] = str(rec.get("content_hash", ""))

    packets: list[WorkPacket] = []
    for expr in catalog.expressions:
        if expr.is_trivial_single_symbol:
            continue
        if (not expr.display) and expr.complexity_score < min_inline_complexity:
            continue

        win = _paragraph_window(
            catalog.paragraphs,
            expr.para_index,
            before=context_before,
            after=context_after,
            max_chars=2200,
        )
        constituent_glosses = [
            sym_glosses[sid]
            for sid in expr.symbol_ids
            if sid in sym_glosses
        ]
        chash = stable_hash(
            expr.expr_id,
            expr.content_hash,
            *[w["text"] for w in win],
            *[f"{g['symbol_id']}:{g['short_gloss']}" for g in constituent_glosses],
        )
        if done_expr_hashes.get(expr.expr_id) == chash:
            continue

        payload = {
            "expr_id": expr.expr_id,
            "display": expr.display,
            "raw_tex": expr.raw_tex,
            "heading_path": expr.heading_path,
            "section_id": expr.section_id,
            "para_id": expr.para_id,
            "complexity_score": expr.complexity_score,
            "symbol_ids": expr.symbol_ids,
            "bound_symbol_ids": expr.bound_symbol_ids,
            "sub_spans": [asdict(sp) for sp in expr.sub_spans],
            "constituent_symbol_glosses": constituent_glosses,
            "context_window": win,
        }
        est = len(expr.raw_tex) + sum(len(w["text"]) for w in win) + len(constituent_glosses) * 140 + 300
        packets.append(
            WorkPacket(
                packet_id=f"pkt_expr_{expr.expr_id}",
                packet_type="expression_isolated",
                isolated=True,
                isolation_reason="equation_contextual_isolation",
                content_hash=chash,
                target_ids=[expr.expr_id],
                estimated_chars=est,
                payload=payload,
            )
        )

    return packets


def plan_marginalia_packets(
    catalog: DocumentCatalog,
    *,
    existing_annotations: list[dict[str, Any]] | None = None,
    selected_anchors: list[dict[str, Any]] | None = None,
    recall_gap_paras: int = 8,
    words_per_aside: int = 350,
) -> dict[str, Any]:
    """Build Skill 2 marginalia plan: holistic triage packet + optional isolated drafting packets."""
    anchor_report = mine_anchors(
        catalog,
        recall_gap_paras=recall_gap_paras,
        words_per_aside=words_per_aside,
    )
    sym_glosses = {
        str(rec["symbol_id"]): rec
        for rec in (existing_annotations or [])
        if rec.get("kind") == "symbol" and rec.get("symbol_id")
    }
    done_aside_hashes = {
        str(rec["anchor_id"]): str(rec.get("content_hash", ""))
        for rec in (existing_annotations or [])
        if rec.get("kind") == "aside" and rec.get("anchor_id")
    }

    # Holistic triage packet (compact outline + top anchor candidates)
    section_outline = [
        {
            "section_id": s.section_id,
            "heading_path": s.heading_path,
            "line_start": s.line_start,
            "line_end": s.line_end,
            "paragraph_count": sum(1 for p in catalog.paragraphs if p.section_id == s.section_id),
            "math_count": sum(1 for e in catalog.expressions if e.section_id == s.section_id),
        }
        for s in catalog.sections
    ]
    triage_candidates = anchor_report["candidates"][: max(12, anchor_report["recommended_budget"] * 3)]
    triage_packet = WorkPacket(
        packet_id="pkt_aside_triage",
        packet_type="aside_triage",
        isolated=False,
        isolation_reason=None,
        content_hash=stable_hash(catalog.source_sha256, str(len(triage_candidates))),
        target_ids=[c["anchor_id"] for c in triage_candidates],
        estimated_chars=len(triage_candidates) * 350 + len(section_outline) * 100,
        payload={
            "recommended_budget": anchor_report["recommended_budget"],
            "min_para_spacing": anchor_report["min_para_spacing"],
            "section_outline": section_outline,
            "anchor_candidates": triage_candidates,
        },
    )

    # Isolated drafting packets for selected anchors (or top-K within budget if none explicitly chosen)
    para_by_id = {p.para_id: p for p in catalog.paragraphs}
    if selected_anchors is None:
        # Enforce min_para_spacing greedily among highest-scoring candidates up to budget
        chosen: list[dict[str, Any]] = []
        used_paras: list[int] = []
        for cand in anchor_report["candidates"]:
            if len(chosen) >= anchor_report["recommended_budget"]:
                break
            pidx = int(cand["para_index"])
            if all(abs(pidx - u) >= anchor_report["min_para_spacing"] for u in used_paras):
                chosen.append(cand)
                used_paras.append(pidx)
        chosen.sort(key=lambda c: int(c["para_index"]))
    else:
        chosen = selected_anchors

    draft_packets: list[WorkPacket] = []
    for cand in chosen:
        aid = str(cand["anchor_id"])
        pid = str(cand["para_id"])
        para = para_by_id.get(pid)
        if para is None:
            continue
        win = _paragraph_window(catalog.paragraphs, para.para_index, before=2, after=1, max_chars=2400)
        rel_syms: list[dict[str, Any]] = []
        seen_s: set[str] = set()
        for r in cand.get("recalled_symbols", []):
            sid = str(r["symbol_id"])
            if sid not in seen_s:
                seen_s.add(sid)
                rel_syms.append(sym_glosses.get(sid, r))
        for sid in cand.get("novel_symbols", []):
            if sid not in seen_s and sid in sym_glosses:
                seen_s.add(sid)
                rel_syms.append(sym_glosses[sid])

        chash = stable_hash(aid, para.text, *[w["text"] for w in win])
        if done_aside_hashes.get(aid) == chash:
            continue
        draft_packets.append(
            WorkPacket(
                packet_id=f"pkt_aside_{aid}",
                packet_type="aside_isolated",
                isolated=True,
                isolation_reason="aside_contextual_isolation",
                content_hash=chash,
                target_ids=[aid],
                estimated_chars=sum(len(w["text"]) for w in win) + len(rel_syms) * 140 + 300,
                payload={
                    "anchor": cand,
                    "context_window": win,
                    "relevant_symbol_glosses": rel_syms,
                },
            )
        )

    return {
        "anchor_report": anchor_report,
        "triage_packet": asdict(triage_packet),
        "draft_packets": [asdict(p) for p in draft_packets],
    }


def build_annotation_plan(
    catalog: DocumentCatalog,
    *,
    existing_annotations: list[dict[str, Any]] | None = None,
    max_batch_size: int = 10,
    include_bound_only: bool = False,
    min_inline_complexity: float = 4.0,
) -> dict[str, Any]:
    """Create the complete two-pass symbol + expression work plan."""
    sym_packets = plan_symbol_packets(
        catalog,
        existing_annotations=existing_annotations,
        max_batch_size=max_batch_size,
        include_bound_only=include_bound_only,
    )
    expr_packets = plan_expression_packets(
        catalog,
        existing_annotations=existing_annotations,
        min_inline_complexity=min_inline_complexity,
    )
    return {
        "source_path": catalog.source_path,
        "source_sha256": catalog.source_sha256,
        "summary": {
            "total_symbols": len(catalog.symbols),
            "symbol_packets": len(sym_packets),
            "symbol_isolated_packets": sum(1 for p in sym_packets if p.isolated),
            "symbol_batch_packets": sum(1 for p in sym_packets if not p.isolated),
            "expression_packets": len(expr_packets),
        },
        "pass_1_symbols": [asdict(p) for p in sym_packets],
        "pass_2_expressions": [asdict(p) for p in expr_packets],
    }
