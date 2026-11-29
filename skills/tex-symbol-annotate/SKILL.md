---
name: tex-symbol-annotate
description: >
  Mine TeX/KaTeX symbols and equations deterministically (MutaGReP-style AST
  cataloging) and annotate them with grounded global + local explanations
  rendered as interactive tooltips, KaTeX \htmlData sub-spans, collapsible inline
  keys, or sidecar JSON. Use when the user wants mathematical prose, blog posts,
  papers, or notes with TeX/KaTeX to have explorable symbol/equation glosses.
---

# TeX / KaTeX Symbol & Expression Annotation

Make mathematical writing explorable at both the **atomic symbol** and
**enclosing equation** level without wasting tokens on regex parsing or
full-document stuffing.

Deterministic Python handles extraction, TeX AST decomposition, co-occurrence
clustering, overloading detection, idempotent caching, validation, and
rendering. The agent focuses exclusively on semantic annotation.

## Running the CLI

Prefer `tex-mining` if installed (`pip install -e .` or `uv tool run`), or run
directly from the repo checkout with zero external dependencies:

```bash
PYTHONPATH=src python3 -m tex_mining <command> ...
```

All intermediate files live under `.tex-mining/` (gitignored) so runs are
resumable and idempotent.

## Workflow

### Step 1 — Deterministic Mining (Zero LLM Tokens)

```bash
tex-mining mine <document> -o .tex-mining/catalog.json
tex-mining stats .tex-mining/catalog.json
```

Inspect the stats output: note the count of free symbols, bound-only dummy
variables, overloading suspects, and display vs. inline equations.

### Step 2 — Build Pass 1 Work Plan (Symbols)

```bash
tex-mining plan .tex-mining/catalog.json \
  -a .tex-mining/annotations.jsonl \
  -o .tex-mining/plan.json
```

Notice how the planner applies MutaGReP-style batching vs. contextual isolation:

- **`symbol_batch` packets (batched)**: Co-occurring free symbols are clustered
  together (default max 10) so related notation (e.g. a tuple of spaces, maps,
  and indices) receives mutually consistent terminology.
- **`symbol_isolated` packets (isolated)**: Symbols flagged as
  `overloading_suspect` are pulled into isolated per-symbol packets with
  separate excerpts per section so you verify whether the glyph keeps one
  meaning or shifts scope across sections.

### Step 3 — Annotate Pass 1 (Symbols)

Read `references/annotation-rubric.md` before writing glosses.

For each packet in `pass_1_symbols`:
- Process `symbol_isolated` packets **in isolation** (separate turn or subagent
  per packet) so meanings from other symbols do not bleed in.
- Process `symbol_batch` packets one batch at a time (or in parallel subagents).
- Append one JSON object per symbol to `.tex-mining/annotations.jsonl`:

```json
{
  "kind": "symbol",
  "symbol_id": "sym_alpha_3f9a",
  "canonical_tex": "\\alpha",
  "short_gloss": "Discount factor weighting future rewards in (0, 1).",
  "global_role": "Controls the effective horizon across all value-iteration recurrences in Sections 2-4.",
  "domain_or_type": "real scalar in (0, 1)",
  "first_defined_hint": "Section 2 (Value Iteration)",
  "single_meaning_confirmed": true,
  "scope_overrides": [],
  "content_hash": "<copy content_hash from packet>"
}
```

If an `overloading_suspect` symbol genuinely changes meaning across sections,
set `"single_meaning_confirmed": false` and populate `scope_overrides`:
`[{"section_id": "sec_03_...", "short_gloss": "...", "global_role": "..."}]`.

### Step 4 — Re-plan Pass 2 (Expressions Seeded With Symbol Glosses)

Re-run `plan` passing the updated `annotations.jsonl`:

```bash
tex-mining plan .tex-mining/catalog.json \
  -a .tex-mining/annotations.jsonl \
  -o .tex-mining/plan.json
```

Each `pass_2_expressions` packet is **contextually isolated** (1 expression per
packet) and seeded *only* with:
1. The expression's raw TeX + hierarchical `sub_spans` (rows, LHS/RHS, fractions, big ops)
2. The resolved Pass 1 glosses for **only** the symbols occurring in this expression
3. A tight local prose window around the expression

### Step 5 — Annotate Pass 2 (Expressions)

Annotate each `expression_isolated` packet in isolation (never batch 15+
complex equations into one prompt — quality degrades toward the end). Append
one JSON object per expression to `.tex-mining/annotations.jsonl`:

```json
{
  "kind": "expression",
  "expr_id": "eq_0004",
  "short_gloss": "Expresses the stationary distribution as the left eigenvector of the transition matrix.",
  "global_role": "Anchors the long-run convergence theorem proved in Section 3.",
  "sub_span_glosses": {
    "eq_0004.s1": "Next-step state distribution after applying transition kernel P",
    "eq_0004.s2": "Unchanged stationary distribution pi"
  },
  "local_symbol_notes": {},
  "content_hash": "<copy content_hash from packet>"
}
```

Only add `local_symbol_notes` when a symbol takes a notable local role or
specialization inside that specific equation. Do not repeat its global gloss.

### Step 6 — Deterministic Validation

```bash
tex-mining validate .tex-mining/catalog.json .tex-mining/annotations.jsonl
```

Resolve all errors (unknown IDs, hallucinated `span_id`, ungrounded symbol refs,
unbalanced braces or `$`) and inspect warnings (tautological glosses, tooltip
length > 260 chars, unresolved overloading suspects).

### Step 7 — Render in the User's Chosen Display Mode

Consult `references/display-modes.md` and `references/katex-gotchas.md` when
helping the user choose a mode:

| Mode | KaTeX `trust` needed? | Best for |
|------|------------------------|----------|
| `sidecar` | No | Cleanest source diff; static sites loading `annotations.json` + JS |
| `tooltip` | No (`trust: false` safe) | Portable `?` info trigger on equations/inline math; raw TeX untouched |
| `subspan` | **Yes (`trust: true`)** | Hover/tap *individual symbols inside equations* via `\htmlData` + enclosing equation breadcrumb |
| `inline` | No (zero JS!) | Collapsible `<details>` notation keys under display equations (works in GitHub/RSS) |

Example render command:

```bash
tex-mining render .tex-mining/catalog.json .tex-mining/annotations.jsonl \
  --mode tooltip \
  --sidecar-out out/annotations.json \
  --assets-dir out/assets \
  -o out/annotated.md
```

## References

- `references/annotation-rubric.md` — Writing crisp, non-circular, text-grounded glosses
- `references/display-modes.md` — Choosing between `sidecar`, `tooltip`, `subspan`, `inline`, and `marginalia`
- `references/katex-gotchas.md` — `trust: true` safety, TeX spacing preservation, mobile/keyboard a11y
