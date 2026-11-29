---
title: Prove annotated TeX renders, and renders identically (Node KaTeX + pixel parity)
status: open
priority: 2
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
- [ ] same check for tex_mining's `subspan` renderer (does it wrap operators? which claim holds?)
- [ ] `--operators` mode (wrapping relations/binaries) has not been pixel-checked at scale

### 2026-11-29 | claude-code | note

Evidence: `texmine verify examples/random-walks/random-walks.md --pixels` → 50/50 spans
pixel-identical (KaTeX 0.16.22, Chromium, DPR 1). This covers identifiers, scripts,
applications, sub-expressions and the empty equation marker, not wrapped operators.

