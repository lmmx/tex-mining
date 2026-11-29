---
title: Prove annotated TeX renders, and renders identically
status: open
priority: 3
kind: eval
needs: shell, node
needs_owner: 
paths: src/texmine/js/, src/texmine/verify.py, tests/test_katex_parity.py, .github/workflows/
done_when: pixel parity runs in CI on every push, and parity is established (or the differences documented) for KaTeX 0.13 and 0.15 as well as 0.16
---

## Question

Every rewrite must (a) render without KaTeX error under `trust: c => c.command === '\\htmlData'`
and (b) look the same as the original. How do we check (b) cheaply and in CI?

## Where it stands

Manual checks so far (texmine session, KaTeX 0.16.22): wrapping `=`, `+`, `\sum` (with `\mathop`)
keeps spacing; an empty leading `\htmlData{..}{}` is transparent to unary minus, `\tag`, `\\`.
The only observable change is fewer inline line-break opportunities (KaTeX fuses the `base`).

## Threads


- [x] katex_check.mjs, pixel_parity.mjs, texmine verify
- [x] settle the operator-wrapping claim (pixel-identical in 0.16.22)
- [ ] Playwright Chromium in CI so tests/test_katex_parity.py runs there (it skips without it)
- [ ] parity at KaTeX 0.13 / 0.15 (sites pin old versions)
- [ ] MathJax: see mathjax-backend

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

### 2026-11-29 | claude-code@72049b9d | note

Node helpers moved into the package (`src/texmine/js/`); `texmine setup-js` installs KaTeX into a cache, so an installed texmine verifies outside a checkout (checked from a clean venv).
