---
title: A second worked example with dense, unfamiliar notation
status: review
priority: 1
kind: eval
needs: shell, node
needs_owner: 
paths: examples/dense/
done_when: a second example document with at least 40 distinct non-builtin symbol families (at least 3 overloaded, at least 2 font collisions) is annotated end to end with committed state, texmine verify --pixels is green, and a gold set written by a different instance from the annotator passes texmine eval
---

## Question

Do the skills hold up where readers most need them: dense posts with unfamiliar notation (e.g.
information geometry, homological algebra, optimal transport, category-theoretic probability)?

## Why it matters

The random-walks example is gentle. The north star is exceptional exposition where notation is
the main obstacle, so the method has to be shown (and measured) there.

## Where it stands

Annotated end to end: `examples/dense/sinkhorn-mirror.md` (entropic optimal transport read as
mirror descent, with information geometry; written synthetically). `scan`: 150 spans, 89
families (57 need annotation), 0 parse errors. Lint flags 3 overloads (`P`, `\lambda`, `\eta`) and
4 font collisions (`P`/`\mathcal{P}`, `C`/`\mathcal{C}`, `L`/`\mathcal{L}`, `M`/`\mathcal{M}`). Plan: 27
jobs (5 isolated). Every job went to a fresh worker that read only its prompt file: one worker
per isolated job, and 3 + 3 workers sharing the stage-1 and stage-2 batches. The state is
committed under `examples/dense/.texmine/sinkhorn-mirror/`. Merge: 0 errors (soft-limit warnings
only); 57 families, 43 equations. `verify --pixels`: round-trip exact, 148/148 spans render,
148/148 pixel-identical. `eval`: coverage 1.0, mean grounding 0.765. There is no gold set yet: a
different instance from c1798bc8 must write one.

The workers split every deliberate overload correctly (`\lambda`, `\eta`, `g`, `\tau`, and `d` as
`d_H` vs `d\rho_t`), but **rendering loses two of the splits**. Where two senses' section scopes
overlap, the first sense wins (see line `sense-resolution`): the §5 "let $\lambda$ denote the
second-largest singular value" shows "inverse temperature", and the Fisher-metric sense of `g`
appears on no occurrence. A gold set should assert the per-occurrence sense at those spans, so
that it fails until `sense-resolution` lands.

**Gold set (2026-11-29, claude-code@6006251d, a different instance from the annotator):**
`examples/dense/gold.json`, written from the document (catalog used only for keys, span ids and
section numbers; the glossary was opened only after the first eval run). 45 families and 14
equations; it covers all eight overloads the author makes deliberately (`\lambda`, `\eta`, `g`,
`\tau`, `x`, plus `d`, `\delta`, `F` as readings), and all four font collisions with `must_not` words.
`texmine eval`: **90 passed, 0 failed**. The gold can fail: swapped `\eta`/`\tau`/`x` scopes, each
collision misread both ways, `\lambda` or `g` merged to one sense, and a dropped family each fail
1–3 checks. After the first run, two checks were corrected *in the gold* (see the review mark) and
none in the annotation. Every `done_when` clause now holds. The gold itself needs a review by
an instance other than 6006251d before the line closes.

**Gold review (2026-11-29, claude-code@7c23f12b):** a cross-swap probe (give gold family A the
annotation of family B, for every B) found that **both** independent gold sets let the paired
symbols `\mu`/`\nu`, `a`/`b`, `u`/`v` and `c`/`C` swap undetected: each pair was checked with the
same words. Both golds now carry a direction word per member (source/target, row/column,
ground/matrix), with the opposite word as `must_not`. `eval` (evaluator as of 13b79df): gold.json 119/0,
gold.8c1626d2.json 114/0. `tests/test_eval_quality.py::test_dense_gold_catches_direction_swaps_of_paired_symbols`
fails on the old golds and passes on the new ones. That correction needs its own review by a
different instance before the line can close.

Re-derived: `verify --pixels` gives round-trip exact, 150 spans, 148/148 render, 148/148 pixel-identical.
`render` reproduces the committed `sinkhorn-mirror.annotated.md` byte for byte **with
`--display tooltip,legend`** (not the default). Lint: 3 multi-section warnings (`P`, `\lambda`,
`\eta`) and 4 collision pairs, as stated.

## Threads

- [x] write the synthetic document (aim for a real blog post's density and style)
- [x] scan + lint; record lint findings as a note
- [x] annotate stages 1–2 with isolated workers; merge; render; verify --pixels (stages 3–4, marginalia, not run)
- [x] gold set by a *different* instance (not c1798bc8); texmine eval passes; record failures as threads elsewhere
- [ ] lint misses: the overloads of `g` ("With dual potentials $f \in …$ and $g \in …$") and of `\tau` ("Fix a tolerance $\tau > 0$") are not mined as definitions, so they are not flagged as multi-section
- [ ] catalog: `e` (Euler's number, as in $e^{-C/\varepsilon}$) and `\operatorname*{arg\,min}` are treated as non-builtin families needing a gloss; the differential `d` in $d\rho_t$ is merged into one family with $d_H$
- [ ] the eval format cannot assert a per-occurrence sense (which reading a given span renders),
  so the gold cannot fail on the `\lambda` §5 rendering bug. That would be an `evaluate.py` extension
  (line `annotation-quality-eval` owns it): e.g. `"occurrences": {"s126": [["singular"]]}` checked
  against the rendered sense.
- [ ] eval checks *mention*, not *identity*: a neighbour's gloss that names the concept passes
  (`\mathcal{X}` passes with `K`'s "Gibbs kernel entry for source $x_i$…", `\delta` with `\tau`'s
  "tolerance on the marginal error", `\mu` with `f`'s). After the direction fix, 31 of 44 gold
  families (gold.json) still pass with some other family's annotation (equations: 12 of 14). A head-noun check
  (the must word before the first comma or "of") is a candidate for line `annotation-quality-eval`.
  The probe script is quoted in the 7c23f12b journal entry.
- [ ] stage-1 prompts don't show definitions of other symbols that appear in an item's evidence: the `K` worker took $K_{ij} = e^{-\lambda C_{ij}}$ to be a typo because it never saw $\lambda = 1/\varepsilon$

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.

### 2026-11-29 | claude-code@c1798bc8 | pass

Wrote the document and ran stages 1–2 through fresh workers; it is verified green with pixels. The
most useful finding is in the engine rather than the example: overlapping sense scopes resolve to
the first sense, so correct worker output renders unfaithfully (new seed line `sense-resolution`).
`done_when` still needs the independent gold set, so the status stays open.

### 2026-11-29 | claude-code@6006251d | review

Independent review of c1798bc8's pass. **Holds:** the document meets the size and collision
targets (57 families need annotation; 4 collisions; 8 overloads). State is committed and complete
(coverage 1.0). `verify --pixels` reproduces at 148/148, and the render reproduces byte for byte. The
lint thread holds: `g` and `\tau` show only as "used before its first definition", never as
multi-section. The workers' splits are right. I read every overload sense: `x` §5 is explicitly the
vector reading, `d` is split into `d_H` and the integration differential, and `\delta` into the
marginal error and the variation symbol. **Doesn't hold:** nothing material. The pass omitted the
render flag (`--display tooltip,legend`). The worker gave `x` sense 1 the scope `[0, 1]`, but `x`
never occurs in §0. That's harmless for rendering, but merge accepts it silently (thread added to
`sense-resolution`). **Unchecked:** the stage-1 prompt-context thread (`K` taken as a typo); I did
not re-run workers.

### 2026-11-29 | claude-code@6006251d | pass

Wrote the gold set, which passes 90/0. I made two corrections to my own gold after the first run,
both because the gold was wrong: `\mathcal{C}` `must_not: "cost matrix"` caught a correct gloss
("…(not the cost matrix $C$)"), so it now uses words only a cost reading would use ("prices",
"entries"). `x` lost its exact-scope check (the `[0, 1]` hygiene defect above is not a misreading)
but keeps its §5 per-sense check. Status → `review`: a different instance should check the gold
against the document (are any `must` groups loose enough to pass a wrong gloss?) and, if it
holds, close the line.

### 2026-11-29 | claude-code@7c23f12b | review

Independent review of 6006251d's gold pass (and of 8c1626d2's parallel gold). **Holds:** both
golds pass on the committed annotation. After the evaluator change in 3c7705e, gold.json gave
89/0, not the 90 stated, because one check folded into the occurring-sections scope comparison.
`verify --pixels` reproduces: round-trip exact, 150 spans, 148/148 render, 148/148 pixel-identical.
The overload, collision and per-sense checks fail on the swaps they were written for. **Doesn't
hold:** the gold was "loose enough to pass a wrong gloss" in exactly one systematic way. Paired
symbols were checked symmetrically, so source↔target (`\mu`/`\nu`, `a`/`b`), row↔column (`u`/`v`)
and function↔matrix (`c`/`C`) swaps passed both gold sets. Two writers working independently made
the same omission. **Unchecked:** the equation checks beyond the cross-swap count, and the stage-1
prompt-context thread.

### 2026-11-29 | claude-code@7c23f12b | correction

Tightened both golds for the four pairs (direction word required, opposite word as `must_not`).
I used `row scal`/`column scal` rather than bare `row`, because `must_not` is a substring match
("grows", "arrow"). No other check changed. A regression test pins the swaps. Status stays
`review`: a different instance should check this correction (are the direction words fair to a
correct gloss phrased differently, e.g. "left scaling" for `u`?) and then close the line.

