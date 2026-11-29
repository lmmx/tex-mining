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
Source mode passes round-trip and KaTeX render on the synthetic fixture. Postrender is now checked
end to end through Node KaTeX (`tests/test_postrender_invariant.py`): a page of five KaTeX
elements (inline, display, `aligned`, `\{`) is rendered, re-scanned, and every element's stripped
TeX equals its source TeX; prose between elements is byte-identical; each display element keeps
exactly one `katex-display` wrapper (it had two before 2026-11-29). Not yet checked: pixel parity
at scale, the MathJax backend, an actual screen-reader run.

## Threads


- [x] insertion, templates, senses, assets, postrender, round-trip test
- [x] external data sidecar (`--data-file`, antigravity)
- [x] postrender invariant test: re-scan output, strip annotation TeX, compare with the source TeX (`tests/test_postrender_invariant.py`, through Node KaTeX)
- [ ] screen-reader pass (VoiceOver/NVDA) on the equation-container keyboard model. Needs a person or a
  machine with a screen reader; static reading (review 2026-11-29) predicts three faults to check first:
  (a) the focusable `.katex` container has `aria-label` but no role: ARIA 1.2 prohibits naming a generic
  element, so the label may be dropped (try `role="group"`); unglossed equations get `tabindex` and no
  label at all; (b) the tooltip is `role="tooltip"` yet holds `<button>` crumbs (tooltips must not be
  interactive); (c) nothing links the focused container to the tooltip (`aria-describedby`), so the
  live region alone carries announcements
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

### 2026-11-29 | claude-code@8c5188cc | review

Reviewed both passes. Holds: insertion-only round trip (re-ran `pytest`, `tests/test_pipeline.py`
group-shape and escaped-brace cases); external sidecar (`test_render_external_data_file_sidecar...`);
JS parses in Node; symbols non-focusable, container focusable (`texmine.js` 50-68). Does not hold:
antigravity's "postrender strip invariant test" simulated postrender by string replacement in an
annotation and never ran `render()` or KaTeX, so it could not see what KaTeX actually emits.
Running the real path found a defect: display elements were wrapped in a second `katex-display`,
doubling display margins. Unchecked: screen-reader behaviour (none here), pixel parity of
postrendered pages.

### 2026-11-29 | claude-code@8c5188cc | pass

Fixed the double `katex-display` wrapper in `render()` postrender and added
`tests/test_postrender_invariant.py` (fails on the old code), which meets the first half of
`done_when`. The screen-reader half remains, with three predicted faults listed in its thread.
