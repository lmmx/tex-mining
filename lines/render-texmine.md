---
title: texmine render: \htmlData insertion, tooltip/margin/legend/nomenclature, postrender
status: open
priority: 2
needs: shell, node
needs_owner:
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

- [x] `render.py`: interval nesting, brace bare macro args (`\frac ab`), empty leading equation marker
- [x] template filling per occurrence (`{sub.0}` …), sense scoping by section
- [x] `assets/texmine.{js,css}`: tooltip + breadcrumb, keyboard via equation container (KaTeX HTML is aria-hidden), margin, legend, nomenclature
- [x] postrender mode for sites that pre-render KaTeX (re-render via Node, swap by annotation TeX)
- [x] round-trip strip test
- [x] postrender invariant test: re-scan output, strip annotation TeX, compare to source TeX (`tests/test_render_extras.py`)
- [ ] a screen-reader pass (VoiceOver/NVDA) on the equation-container keyboard model
- [x] `--data-file` / `--data-url` external JSON sidecar for sites that strip inline `<script>` in Markdown
- [x] reconcile with tex_mining's `renderers/`: adopted `texmine`'s aria-hidden-aware container keyboard model, ported cross-document family highlighting (`.tm-same-fam`) into `texmine.{js,css}`, and ported insertion-only marginalia (`src/texmine/marginalia.py`, `texmine marginalia`, `skills/tex-marginalia`)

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

