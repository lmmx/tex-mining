---
title: Tooltips for sites that cannot allow \htmlData
status: open
priority: 2
kind: build
needs: shell, node
needs_owner: 
paths: src/texmine/render.py, src/texmine/assets/
done_when: a render mode that needs no KaTeX trust gives equation-level glosses (and a zero-JS inline key variant), is round-trip tested, and is documented in the tex-gloss integration reference
---

## Question

What can a site with locked KaTeX options (no `trust`) still get, without postrender?

## Why it matters

Many hosted blogs can't change KaTeX options or run Node at build time.

## Where it stands

The retired tex_mining engine had a `trust: false` equation-level tooltip and zero-JS inline keys:
`git show 3deca6d:src/tex_mining/renderers/tooltip.py`.

## Threads

- [ ] equation-level wrapper outside the math (span around the delimiters), keyed by span id
- [ ] zero-JS inline keys (`<details>` legend after display math)
- [ ] round-trip strip test

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
