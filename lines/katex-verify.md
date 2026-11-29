---
title: Prove annotated TeX renders, and renders identically (Node KaTeX + pixel parity)
status: open
priority: 3
needs: shell, node
needs_owner:
---

## Question

Every rewrite must (a) render without KaTeX error under `trust: c => c.command === '\\htmlData'`
and (b) look the same as the original. How do we check (b) cheaply and in CI?

## Where it stands

Manual checks so far (texmine session, KaTeX 0.16.22): wrapping `=`, `+`, `\sum` (with `\mathop`)
keeps spacing; an empty leading `\htmlData{..}{}` is transparent to unary minus, `\tag`, `\\`.
The only observable change is fewer inline line-break opportunities (KaTeX fuses the `base`).

## Threads

- [x] `js/katex_check.mjs`: batch-render JSON on stdin, report errors
- [x] `js/pixel_parity.mjs`: Playwright screenshots of original vs annotated per span, pixel diff
- [x] wire into `texmine verify` (`tests/test_pipeline.py::test_verify_katex` runs when Node is present)
- [ ] wire pixel parity into CI (Playwright browser in Actions)
- [x] settle the claim: wrapping operators/relations is pixel-safe in KaTeX 0.16.22 (`tests/test_katex_parity.py`); `katex-gotchas.md` §2 corrected
- [x] `--operators` mode pixel-checked on the worked example: 50/50 identical, with 36 operator wrappers incl. `\sum_{v\in V}`, `\min_f`, `\le`, `\ge`, unary `-`
- [ ] the same parity at other KaTeX versions the skill may meet (0.13–0.15) and in MathJax

### 2026-11-29 | claude-code | note

Evidence: `texmine verify examples/random-walks/random-walks.md --pixels` → 50/50 spans
pixel-identical (KaTeX 0.16.22, Chromium, DPR 1). This covers identifiers, scripts,
applications, sub-expressions and the empty equation marker, not wrapped operators.


### 2026-11-29 | claude-code | pass

Settled the disputed claim with a reproducible test instead of an argument. 9 adversarial
wrapper shapes (operators, relations, display limits, unary minus after the equation marker,
`\tag`, braced bare args, nested sub-expression ⊃ symbol) are pixel-identical to their
originals (`tests/test_katex_parity.py`). Whole-document runs (`texmine verify --pixels`) are
50/50 with and without `--operators`. The only observable effect remains fewer inline line
breaks around wrapped operators.
