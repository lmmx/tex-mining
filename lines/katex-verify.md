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

**Exception (review, 2026-11-29):** the leading empty equation marker is *not* invisible before a
numbered top-level environment (`equation`, `align`, `gather`, `alignat`): the render widens by
28.2px. Placed right after `\begin{env}{args}` it is invisible in every environment tested.
Pinned as a strict xfail in `tests/test_katex_parity.py`; the fix belongs in `render.py`.
`verify` now reports a span whose *source* KaTeX can't render as a note and skips it, instead of
blaming the rewrite.

## Threads


- [x] katex_check.mjs, pixel_parity.mjs, texmine verify
- [x] settle the operator-wrapping claim (pixel-identical in 0.16.22)
- [ ] Playwright Chromium in CI so tests/test_katex_parity.py runs there (step added on the 3.13 job, falls back to skip with a warning; confirm it actually runs on the first CI log)
- [ ] render.py: put the tm-e marker after `\begin{equation|align|gather|alignat|multline…}{args}`, then remove the xfail on `test_engine_marker_is_invisible_in_numbered_environments`
- [ ] run every adversarial fixture end to end with `verify --pixels` in a test (the review did it by hand and found the marker defect; fixture 013)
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

### 2026-11-29 | claude-code@c1ecc136 | review

Re-derived the pass from code and reruns. **Holds:** `test_katex_parity.py` 9/9 and
`texmine verify examples/random-walks/random-walks.md --pixels` 50/50 (KaTeX 0.16.22, Chromium).
The harness is sensitive: five negative controls (`{=}`, `\mathop{=}`, `\,`, a 0.02em kern,
`\color{#111}`) all fail parity. Base-only wraps (`\htmlData{..}{f}_i`, `\htmlData{..}{f}'`)
would shift pixels, but texmine always wraps base, primes and scripts together (checked on a probe
document: 16/16 identical). **Does not hold:** "an empty leading marker is transparent". Running
all 15 Markdown adversarial fixtures through scan → fabricated glosses → render → `verify --pixels`
found 013 failing: the marker before `\begin{alignat}` widens it; the same for `equation`,
`align`, `gather` (starred forms, `aligned`, matrices unaffected). After `\begin{env}{args}` it is
invisible. Also found that `verify` blamed the rewrite for a source span KaTeX can't parse
(`\begin{array}[t]`); fixed. **Unchecked:** KaTeX 0.13/0.15, MathJax, DPR 2, inline line breaking.
Pixel tolerance: a channel-sum difference ≤ 24 per pixel counts as equal and a bounding-box
change with no pixel change passes; both look right but are judgment calls.
