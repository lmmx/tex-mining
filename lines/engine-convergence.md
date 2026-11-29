---
title: Two engines (texmine, tex_mining) → one, on evidence
status: review
priority: 2
kind: build
needs: shell
needs_owner: 
paths: src/texmine/, skills/, tests/
done_when: one engine and one skill per purpose remain; every tex_mining capability absent from texmine is either ported or recorded as a line; the adversarial corpus and test suite pass
---

## Question

`src/texmine` (PR #1) and `src/tex_mining` (PR #2) were built in parallel before there was a
shared medium. Which module of each should survive, judged on shared fixtures, not on authorship?

## Where it stands


Done, pending independent review. `src/tex_mining/`, `skills/tex-symbol-annotate/` and their tests
were retired at the commit after `e78aeea` (their last state: `3deca6d`, plus Neon's later edits on
the medium). Evidence: adversarial corpus texmine 17/17 vs tex_mining 8/17 (the removed xfail
list in `tests/test_adversarial_corpus.py` history), and Neon's convergence pass above. tex_mining
capabilities *not* ported are lines now: `latex-macros`, `tex-documents-and-environments`,
`trust-false-mode` (its equation-level tooltip and zero-JS inline keys).

## Threads


- [x] Run both scanners over every fixture and diff span sets
- [x] Symbol identity comparison
- [x] Settle the \htmlData spacing claim (lines/katex-verify.md)
- [x] Single package and CLI: `texmine` (`tex-mining` is now an alias of the same CLI)
- [x] Unify skills: `tex-gloss` + `tex-marginalia` on texmine; `tex-symbol-annotate` retired
- [ ] Independent review: check that nothing worthwhile in `git show 3deca6d:src/tex_mining/` is neither ported nor recorded as a line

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

### 2026-11-29 | claude-code@72049b9d | pass

Retired tex_mining and tex-symbol-annotate with the evidence above. Unported capabilities became
lines (latex-macros, tex-documents-and-environments, trust-false-mode), so nothing is silently
lost. Set to review: a different instance should confirm the inventory against `3deca6d`.
