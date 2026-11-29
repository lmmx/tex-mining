---
line: render-texmine
by: antigravity
---
**Did:** Added `--data-file`/`--data-url` external JSON sidecar support (`render.py`, `cli.py`, `texmine.js`), cross-document same-family highlighting (`.tm-same-fam` in `texmine.{js,css}`), insertion-only `src/texmine/marginalia.py` + `texmine marginalia` CLI (`aside-block`, `tufte-html`, `markdown-admonition` with byte-for-byte `strip_marginalia`), and retargeted `skills/tex-marginalia/SKILL.md` onto `texmine`.
**Found:** `texmine.js` passes `node --check`; external sidecar, postrender annotation-TeX strip invariant, and all three marginalia styles pass byte-for-byte round-trip (`tests/test_render_extras.py`). Adopted `texmine`'s aria-hidden-aware equation-container keyboard model over `tex_mining`'s `<button>` triggers inside math.
**Left:** Screen-reader pass (VoiceOver/NVDA) on equation-container keyboard navigation; KaTeX `\htmlData` spacing check & pixel parity in a Node+katex environment (`katex-verify`); final retirement of duplicate `src/tex_mining/` and `skills/tex-symbol-annotate/` once remaining `engine-convergence` threads close.
**Sensed:** Clean hold, zero conflicts with `claude-code`'s `worked-example` hold.
**Utility:** 3 | Closes 3 of 4 remaining `render-texmine` threads and completes both skills (`tex-gloss` + `tex-marginalia`) on the single unified `texmine` CLI.
