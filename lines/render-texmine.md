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
- [ ] postrender invariant test: re-scan output, strip annotation TeX, compare to source TeX (`verify` covers source mode only)
- [ ] a screen-reader pass (VoiceOver/NVDA) on the equation-container keyboard model
- [ ] `--data file` for sites that strip inline `<script>` in Markdown
- [ ] reconcile with tex_mining's `renderers/` (see engine-convergence): its `<button>` triggers vs this aria-hidden-aware container model

### 2026-11-29 | claude-code | pass

Built the renderer to `docs/design.md` §5, plus `verify` (round-trip, span structure, KaTeX
render, optional pixel parity via `js/pixel_parity.mjs`). One deliberate departure from
tex_mining's `katex-gotchas.md`: symbols stay *non-focusable*, because KaTeX's HTML layer is
`aria-hidden` and focusable descendants of aria-hidden content are an accessibility fault.
The equation container takes focus instead, and arrow keys walk its symbols. This wants an
adversarial reading.

