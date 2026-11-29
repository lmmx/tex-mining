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
exactly one `katex-display` wrapper (it had two before 2026-11-29). The keyboard model is checked
in Chromium's accessibility tree (`tests/test_a11y_keyboard.py` via `js/a11y_probe.cjs`). Every focus
stop is a named `role="group"`. The popup is not a tooltip (it holds buttons). The focused equation
points to it with `aria-describedby` (except when its own gloss is already its name). Arrow-key moves
are announced as plain text through a hidden `role="status"`, and moving focus clears a stale pin.
The equation marker now sits after `\begin{env}{args}`, so numbered environments keep pixel parity.
Not yet checked: a real screen reader, `multline` (any `\htmlData` inside it changes the layout;
strict xfail), and the MathJax backend.

## Threads


- [x] insertion, templates, senses, assets, postrender, round-trip test
- [x] external data sidecar (`--data-file`, antigravity)
- [x] postrender invariant test: re-scan output, strip annotation TeX, compare with the source TeX (`tests/test_postrender_invariant.py`, through Node KaTeX)
- [x] accessibility-tree pass on the keyboard model (2026-11-29, d50ad6e1): predicted faults (a)–(c) confirmed
  and fixed, plus unnamed stops and a stale pinned tooltip; regression test `tests/test_a11y_keyboard.py`
- [ ] screen-reader pass (VoiceOver/NVDA) on the keyboard model. Needs a person or a machine with a screen
  reader. Check: is the group name read on focus; is the `role="status"` text read on each arrow press
  without also reading `aria-describedby`; is the KaTeX MathML in the group still reachable in browse mode
- [ ] `multline`: any `\htmlData` inside KaTeX's multline widens the layout (strict xfail
  `test_wrappers_are_invisible_in_multline`); find a wrapping that keeps parity, or skip wrapping inside multline
- [ ] re-render the committed examples (`examples/*/…annotated.md`, `demo.html`) so they embed the current `texmine.js`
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

### 2026-11-29 | claude-code@d50ad6e1 | review

Reviewed 8c5188cc's pass. Holds: `tests/test_postrender_invariant.py` passes with Node KaTeX, and
it fails when the double-wrapper guard in `render()` is reverted (checked by reverting it). Holds:
`verify --pixels` on both committed examples re-rendered (random-walks 50/50, sinkhorn-mirror
148/148). Unchecked by that pass, checked here: the predicted screen-reader faults. They are real
in Chromium's accessibility tree (see the pass below).

### 2026-11-29 | claude-code@d50ad6e1 | pass

Keyboard model checked in the accessibility tree and fixed in `texmine.js`. The new
`tests/test_a11y_keyboard.py` fails on the old script. Fixed the equation-marker parity defect
flagged by the katex-verify review in `render.annotate_tex`, and removed its strict xfail.
`done_when` still needs a real screen-reader run, which this is not, so the status stays open.
The `katex-verify` thread "render.py: put the tm-e marker after …" is done by this pass; its holder
should tick it.
