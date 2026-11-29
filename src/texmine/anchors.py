"""Deterministic readability-bottleneck anchor miner and co-occurrence batch clusterer.

Two zero-inference building blocks operating directly on ``catalog.json``:

1. ``mine_anchors(catalog)`` — ranks candidate paragraphs/blocks for ``tex-marginalia``
   using six deterministic friction signals:
   - long symbol-recall gaps (a non-builtin symbol reappears after many intervening blocks)
   - novel-symbol bursts (several new symbols introduced together in one block)
   - high display-equation complexity (many distinct symbols / nested sub-expressions)
   - notation density spikes (high symbol-to-word ratio)
   - ambiguity boundaries (families flagged ``multi-section-definitions`` or ``font-collision``)
   - structural/inferential pivots paired with math

2. ``cluster_cooccurring_families(catalog, max_batch_size=8)`` — groups ordinary
   ``needs_llm`` families by their co-occurrence graph (with section-of-first-use fill
   for small clusters), answering ``docs/design.md`` §4's open batching question.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any

_PIVOT_RE = re.compile(
    r"\b(?:theorem|lemma|proposition|corollary|definition|remark|axiom|conjecture|"
    r"therefore|hence|consequently|it\s+follows\s+that|equivalently|observe\s+that|"
    r"crucially|in\s+contrast|conversely)\b",
    re.IGNORECASE,
)


def mine_anchors(
    cat: dict[str, Any],
    *,
    recall_gap_blocks: int = 6,
    novel_burst_threshold: int = 3,
    complexity_symbols: int = 5,
    words_per_aside: int = 350,
    min_score: float = 2.0,
) -> dict[str, Any]:
    """Deterministically rank candidate anchor blocks for contextual marginalia / asides."""
    sections = {s["index"]: s for s in cat.get("sections", [])}
    families = cat.get("families", {})
    occs = cat.get("occurrences", {})

    block_sents: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in cat.get("sentences", []):
        block_sents[row["block"]].append(row)

    block_spans: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for sp in cat.get("spans", []):
        if "error" not in sp:
            block_spans[sp["block"]].append(sp)

    all_blocks = sorted(set(block_sents) | set(block_spans))
    total_words = 0
    for b in all_blocks:
        plain = " ".join(r["text"] for r in block_sents.get(b, []))
        plain = re.sub(r"⟦s\d+⟧", " ", plain)
        total_words += len(re.findall(r"[A-Za-z0-9']+", plain))

    last_seen_block: dict[str, int] = {}
    first_seen_block: dict[str, int] = {}
    candidates: list[dict[str, Any]] = []

    for b in all_blocks:
        spans = block_spans.get(b, [])
        sents = block_sents.get(b, [])
        sec_idx = sents[0]["section"] if sents else (spans[0]["section"] if spans else 0)
        sec = sections.get(sec_idx, {"title": "", "path": []})

        block_fams: list[str] = []
        for sp in spans:
            for oid in sp.get("occurrences", []):
                o = occs.get(oid)
                if not o or o.get("category") == "operator" or o.get("is_bound"):
                    continue
                fkey = o["family"]
                frec = families.get(fkey)
                if not frec or frec.get("builtin") or frec.get("only_bound"):
                    continue
                if fkey not in block_fams:
                    block_fams.append(fkey)

        signals: list[str] = []
        suggested_kinds: list[str] = []
        score = 0.0
        recalled: list[dict[str, Any]] = []
        novel: list[str] = []

        for fkey in block_fams:
            frec = families[fkey]
            if fkey not in first_seen_block:
                first_seen_block[fkey] = b
                novel.append(fkey)
            else:
                gap = b - last_seen_block[fkey]
                if gap >= recall_gap_blocks:
                    first_sec_idx = frec["sections"][0] if frec.get("sections") else 0
                    recalled.append(
                        {
                            "family": fkey,
                            "family_id": frec["id"],
                            "gap_blocks": gap,
                            "first_block": first_seen_block[fkey],
                            "first_span": frec.get("first_span"),
                            "defined_in_section": sections.get(first_sec_idx, {}).get("title", ""),
                        }
                    )
            last_seen_block[fkey] = b

        if recalled:
            max_gap = max(r["gap_blocks"] for r in recalled)
            score += min(4.5, 1.8 + 0.12 * max_gap + 0.45 * (len(recalled) - 1))
            signals.append(f"long-recall-gap(count={len(recalled)},max_gap={max_gap})")
            suggested_kinds.append("recall")

        if len(novel) >= novel_burst_threshold:
            score += min(4.0, 1.5 + 0.55 * (len(novel) - novel_burst_threshold + 1))
            signals.append(f"novel-symbol-burst(count={len(novel)})")
            suggested_kinds.append("formal-unpack")

        display_spans = [sp for sp in spans if sp.get("kind") == "display"]
        max_disp_syms = max((sp.get("n_symbols", 0) for sp in display_spans), default=0)
        max_disp_subs = max((len(sp.get("subexprs", [])) for sp in display_spans), default=0)
        if max_disp_syms >= complexity_symbols or max_disp_subs >= 4:
            score += min(4.0, 1.6 + 0.35 * max(0, max_disp_syms - complexity_symbols + 1) + 0.25 * max_disp_subs)
            signals.append(f"high-equation-complexity(syms={max_disp_syms},subexprs={max_disp_subs})")
            suggested_kinds.extend(["intuition", "formal-unpack"])

        plain = " ".join(r["text"] for r in sents)
        words = len(re.findall(r"[A-Za-z0-9']+", re.sub(r"⟦s\d+⟧", " ", plain)))
        total_sym_hits = sum(sp.get("n_symbols", 0) for sp in spans)
        if words >= 10 and total_sym_hits >= 5:
            density = total_sym_hits / max(1, words)
            if density >= 0.18:
                score += min(2.5, 1.2 + density * 3.0)
                signals.append(f"notation-density-spike(ratio={density:.2f})")
                suggested_kinds.append("intuition")

        amb_here = [
            fk for fk in block_fams
            if any(fl in ("multi-section-definitions", "font-collision") for fl in families[fk].get("flags", []))
        ]
        if amb_here:
            score += 2.0
            signals.append(f"ambiguity-boundary(count={len(amb_here)})")
            suggested_kinds.append("caveat")

        if spans and _PIVOT_RE.search(plain):
            score += 1.0
            signals.append("inferential-pivot")
            suggested_kinds.append("bridge")

        if score >= min_score:
            dedup_kinds: list[str] = []
            for k in suggested_kinds:
                if k not in dedup_kinds:
                    dedup_kinds.append(k)
            excerpt = plain if len(plain) <= 280 else plain[:277].rstrip() + "..."
            candidates.append(
                {
                    "anchor_id": f"anc_b{b}",
                    "block": b,
                    "section": sec_idx,
                    "section_path": sec.get("path", []),
                    "line": spans[0]["line"] if spans else 0,
                    "score": round(score, 2),
                    "signals": signals,
                    "suggested_kinds": dedup_kinds or ["intuition"],
                    "recalled": recalled,
                    "novel": novel,
                    "spans": [sp["id"] for sp in spans],
                    "excerpt": excerpt,
                }
            )

    candidates.sort(key=lambda c: (-c["score"], c["block"]))
    budget = max(1, math.ceil(max(1, total_words) / max(100, words_per_aside)))

    return {
        "doc": cat.get("doc", {}),
        "total_words": total_words,
        "recommended_budget": budget,
        "min_block_spacing": 2,
        "candidate_count": len(candidates),
        "candidates": candidates,
    }


def cluster_cooccurring_families(
    cat: dict[str, Any],
    *,
    keys: list[str] | None = None,
    max_batch_size: int = 8,
    isolate_ambiguity: int = 2,
) -> dict[str, list[list[str]]]:
    """Partition families into isolated high-ambiguity units and co-occurring batches.

    When ``keys`` is supplied, clusters only those family keys (preserves caller's
    cache/force filtering); otherwise filters ``needs_llm`` families from ``cat``.
    """
    families = cat.get("families", {})
    isolated: list[list[str]] = []
    batchable: list[str] = []

    iter_keys = keys if keys is not None else [k for k, f in families.items() if f.get("needs_llm")]
    for key in iter_keys:
        f = families[key]
        if f.get("ambiguity", 0) >= isolate_ambiguity:
            isolated.append([key])
        else:
            batchable.append(key)

    remaining_set = set(batchable)
    batches: list[list[str]] = []

    for seed in batchable:
        if seed not in remaining_set:
            continue
        cluster = [seed]
        remaining_set.remove(seed)
        frontier = list(families[seed].get("cooccurs", []))

        while len(cluster) < max_batch_size and frontier:
            nxt = frontier.pop(0)
            if nxt in remaining_set:
                cluster.append(nxt)
                remaining_set.remove(nxt)
                for nb in families[nxt].get("cooccurs", []):
                    if nb in remaining_set and nb not in frontier:
                        frontier.append(nb)

        seed_sec = families[seed]["sections"][0] if families[seed].get("sections") else 0
        if len(cluster) < max(3, max_batch_size // 2):
            for cand in batchable:
                if len(cluster) >= max_batch_size:
                    break
                if cand in remaining_set:
                    cand_secs = families[cand].get("sections", [])
                    if cand_secs and cand_secs[0] == seed_sec:
                        cluster.append(cand)
                        remaining_set.remove(cand)

        batches.append(cluster)

    return {"isolated": isolated, "batches": batches}
