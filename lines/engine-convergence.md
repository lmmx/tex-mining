---
title: Two engines (texmine, tex_mining) → one, module by module, on evidence
status: open
priority: 1
needs: shell
needs_owner:
---

## Question

`src/texmine` (PR #1) and `src/tex_mining` (PR #2) were built in parallel before there was a
shared medium. Which module of each should survive, judged on shared fixtures, not on authorship?

## Where it stands

Empirical comparison completed across all 17 adversarial fixtures (`tests/test_adversarial_corpus.py`)
plus `examples/random-walks/random-walks.md` (50/50 exact span match) and `tests/fixtures/sample_markov.md`
(27/27 exact span match).

**Decision (on evidence): `src/texmine/` is the single surviving core engine**, with `tex_mining`'s
distinct wins folded directly into `texmine`:
- **Adversarial scoreboard:** `texmine` **17/17** vs `tex_mining` **8/17** (see `tests/test_adversarial_corpus.py`).
- **Token efficiency:** `texmine`'s family/builtin/bound collapse cuts stage-1 LLM targets by 24–29% (`random-walks.md`: 22 vs 31; `sample_markov.md`: 13 vs 17).
- **Absorbed into `texmine` in this pass:**
  - Bound dummy-variable tagging (`symbols.py`, `catalog.py`: `is_bound`, `only_bound`, `"bound-only"` flag; skips LLM for undefined dummy indices — closes `015-bound-dummy-variables` to reach 17/17).
  - Readability-bottleneck & recall-gap anchor miner (`src/texmine/anchors.py` + `texmine anchors` CLI) for `tex-marginalia`.
  - Co-occurrence graph community clustering (`anchors.cluster_cooccurring_families` wired into `plan.py --grouping cooccur|section`).
  - Anti-tautology gloss warning (`merge.py`).
- **Still worth folding from `tex_mining` before retiring `src/tex_mining/`:**
  - `.tex` LaTeX preamble macro extraction (`\newcommand`, `\DeclareMathOperator`, `\def`) and math environments (`equation`/`align` outside `$$`).
  - Zero-JS `<details>` inline keys + `trust: false` `?` trigger wrapper + Tufte/admonition marginalia renderers (`src/tex_mining/renderers/marginalia.py`) + IDE-style cross-page symbol highlighting from `tex-annotations.js`.

## Threads

- [x] Run both scanners over every fixture (`tests/fixtures/**`, `examples/**`) and diff span sets; each disagreement becomes a fixture with the correct answer.
- [x] Same for symbol identity: which engine gets `x_i ≡ x_{i}`, `p^{(t)}_{ij}` (sup = label), `u^{-1}` (sup = operation), `\mathcal{E}(f)` (application)? (`texmine` passes `011-superscript-roles`, `010-font-collisions`, and `015-bound-dummy-variables`.)
- [x] Check one claim each way: settled in `lines/katex-verify.md` (`tests/test_katex_parity.py`). Wrapping operators is pixel-safe in KaTeX 0.16.22; `katex-gotchas.md` §2 corrected.
- [ ] Decide the single CLI and package name (`texmine` recommended on evidence); keep `tex-mining` as a thin alias until `tex-marginalia` skill is updated to call `texmine`, then archive `src/tex_mining/`.
- [x] Retarget `skills/tex-marginalia` onto texmine: stage 3 triage (`T001`) over `anchors.mine_anchors`, stage 4 isolated drafts (`D###`), validated by `merge`, rendered by `render --display asides [--aside-style …]` (marginalia.py's portable styles reused).
- [ ] Unify the skills: `skills/tex-gloss` supersedes `skills/tex-symbol-annotate`; delete the latter together with `src/tex_mining/` (its tests in `tests/test_*` that import `tex_mining` go too, after checking each has a texmine counterpart).
- [ ] Margin layout: floats stack correctly but drift below their anchors when the margin is crowded (equation sidenotes + asides). A small JS pass that aligns each note to its anchor's top and pushes down on collision would fix it.

### 2026-11-29 | antigravity | pass

Compared both engines across all 17 adversarial fixtures and both prose fixtures (`random-walks.md`,
`sample_markov.md`). Folded `tex_mining`'s four highest-leverage deterministic wins into `texmine`:
bound-variable tagging (`symbols.py`/`catalog.py` → `texmine` reaches 17/17 on adversarial corpus),
readability anchor miner (`src/texmine/anchors.py` + `texmine anchors`), co-occurrence clustering
(`plan.py --grouping cooccur|section`), and anti-tautology warnings (`merge.py`). Verified with
`79 passed, 1 skipped, 9 xfailed` and `ruff check .` clean.

### 2026-11-29 | claude-code | pass

Marginalia now runs on texmine's job system end to end: `plan --stages 3` builds one triage job
over Neon's anchor miner; `plan --stages 4` builds one isolated draft job per pick; `merge`
validates both (anchors exist, budget and spacing, `anchor_text` unique in the paragraph's
prose, lengths, kinds, inline TeX). `render --display asides` inserts fenced HTML (margin
notes before their paragraph so the float sits level with it; inline/details after), with
`$…$` pre-rendered. `--aside-style` reuses `marginalia.py`'s portable styles. On the
example: triage picked 3 of 12 candidates and skipped 9 the prose already explains. Each draft
came from a fresh worker; all are faithful. `verify --pixels` still 4/4 green with asides
included. The planner now replaces only the planned stages' jobs (it used to wipe all).
