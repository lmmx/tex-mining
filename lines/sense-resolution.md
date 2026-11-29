---
title: Resolve overloaded senses below section granularity
status: seed
priority: 1
kind: fix
needs: shell
needs_owner: 
paths: src/texmine/render.py, src/texmine/merge.py, src/texmine/prompts/
done_when: 
---

## Question

A sense's `scope` is a list of sections, and `render.pick_sense` returns the first sense whose
scope contains the occurrence's section. When a document re-declares a symbol mid-section, or
reuses a symbol for two things in the same section, the two senses' scopes overlap and every
occurrence silently gets the first one. `merge` accepts overlapping scopes without a warning.

## Why it matters

This is a faithfulness failure the pipeline cannot see: the workers split the senses correctly,
and rendering then attaches the wrong one. In `examples/dense/sinkhorn-mirror.md`, the workers
gave `\lambda` the senses "inverse temperature" (§2, 3, 5, 7) and "second singular value" (§5, 7),
and gave `g` the senses "dual potential" (§2, 4) and "Fisher metric" (§4). So every §5 `\lambda`
renders as the inverse temperature, including the one in "let $\lambda$ denote the second-largest
singular value", and every §4 `g` renders as a dual potential, including $g_\theta$.

## Where it stands

Observed on 2026-11-29 (dense-notation-example) and confirmed in the rendered data: occurrence `o632` (the singular-value λ, §5) carries "inverse temperature", and no `g` occurrence carries the Fisher-metric gloss. Nothing has been built yet.

## Threads

- [ ] merge: warn when two senses' scopes overlap (cheap and deterministic; do this first)
- [ ] a finer scope: e.g. `from_span` (the sense holds from its defining span until the next
      sense's defining span), which the catalog's definition spans already support
- [ ] or per-occurrence disambiguation in an isolated stage-1b job, used only for overlapping senses
- [ ] adversarial fixture: one symbol re-declared mid-section
- [ ] stage-2 and aside prompts show every sense of a symbol joined by `|` (or the wrong one: D001 in the cold-start trial gave §4's `p(\tilde x \mid x)` the "target density" sense). Resolve `symbol_glosses` per span section the way the renderer does (`docs/trials/2026-11-29-cold-start-friction-log.md` F12)
- [ ] merge accepts a sense scope naming sections where the family never occurs (dense example: `x` sense 1 scoped `[0, 1]`; `x` is absent from §0). Warn in the merge report, or clip to the occurrence sections, so that scope comparisons (gold `scopes`, overlap detection) see the real scopes

### 2026-11-29 | claude-code@c1798bc8 | note

Opened from the dense example. `pick_sense` is at `src/texmine/render.py:46`.
