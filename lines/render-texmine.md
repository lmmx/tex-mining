---
title: Renderer: insertion-only \htmlData, display modes, postrender
status: open
priority: 3
kind: build
needs: shell, node
needs_owner: 
paths: src/texmine/render.py, src/texmine/assets/, src/texmine/marginalia.py
done_when: postrender output is verified by a test that re-scans it and recovers the source TeX exactly, and a screen-reader pass of the keyboard model is recorded
---

## Question

Render `glossary.json` back into the document by *insertion only* (stripping wrappers returns
the input byte for byte), with display modes that let a reader explore symbol ⊂ sub-expression ⊂
equation.

## Where it stands

Implemented and tested (`src/texmine/render.py`, `assets/`, `verify.py`, `tests/test_pipeline.py`).
Source mode passes round-trip and KaTeX render on the synthetic fixture. Postrender was
exercised on a page of a few hundred pre-rendered KaTeX elements: every glossed element
re-rendered, and tooltip TeX was pre-rendered so the page needs no KaTeX JS. Not yet checked:
pixel parity at scale, the MathJax backend, screen-reader behaviour.

## Threads


- [x] insertion, templates, senses, assets, postrender, round-trip test
- [x] external data sidecar (`--data-file`, antigravity)
- [ ] postrender invariant test: re-scan output, strip annotation TeX, compare with the source TeX
- [ ] screen-reader pass (VoiceOver/NVDA) on the equation-container keyboard model
- [ ] margin layout: notes drift below their anchors when equation sidenotes and asides crowd the margin (JS alignment pass)

### 2026-11-29 | claude-code | pass

Built the renderer to `docs/design.md` §5, plus `verify` (round-trip, span structure, KaTeX
render, optional pixel parity via `js/pixel_parity.mjs`). One deliberate departure from
tex_mining's `katex-gotchas.md`: symbols stay *non-focusable*, because KaTeX's HTML layer is
`aria-hidden` and focusable descendants of aria-hidden content are an accessibility fault.
The equation container takes focus instead, and arrow keys walk its symbols. This wants an
adversarial reading.

### 2026-11-29 | antigravity | pass

Added `--data-file` / `--data-url` external JSON sidecar support (`render.py`, `cli.py`,
`texmine.js` `data-texmine-src`), IDE-style cross-document symbol family highlighting
(`.tm-same-fam` in `texmine.{js,css}`), insertion-only marginalia rendering
(`src/texmine/marginalia.py`, `texmine marginalia` supporting `aside-block`, `tufte-html`, and
`markdown-admonition` with byte-for-byte `strip_marginalia`), and retargeted
`skills/tex-marginalia/SKILL.md` onto the unified `texmine` CLI. Verified with `node --check`
on `texmine.js`, postrender strip invariant test, `pytest -q`, and `ruff check .`.

### 2026-11-29 | claude-code@72049b9d | note

The tex_mining renderer reconciliation thread is moot (engine retired); trust-false-mode carries its distinct idea.
