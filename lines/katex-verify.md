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

- [ ] `js/katex_check.mjs`: batch-render JSON on stdin, report errors
- [ ] `js/pixel_parity.mjs`: Playwright screenshots of original vs annotated per span, pixel diff
- [ ] wire both into `texmine verify` / `tex-mining validate` and CI (skip if Node absent)
