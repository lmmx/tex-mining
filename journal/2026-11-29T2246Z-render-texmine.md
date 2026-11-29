---
line: render-texmine
by: claude-code@d50ad6e1
---
**Did:** Reviewed 8c5188cc's pass (the postrender test fails on the old double-wrapper code and passes now). Walked the keyboard model in Chromium's accessibility tree (`js/a11y_probe.cjs`), fixed what it showed in `texmine.js`, and pinned it in `tests/test_a11y_keyboard.py`. Moved the empty equation marker after `\begin{env}{args}` in `render.annotate_tex` and removed the strict xfail on `test_engine_marker_is_invisible_in_numbered_environments`.
**Found:** All three predicted screen-reader faults were real in the tree, plus two more: 39 of 50 focus stops on the worked example had no accessible name, and tabbing into an unglossed equation left the previous equation's pinned tooltip showing. Separately, inside KaTeX `multline` any `\htmlData` (the marker in any position, or a plain symbol wrap) changes the layout width (352 to 536 px). This is pinned as a strict xfail; I found no placement that avoids it.
**Left:** A real VoiceOver/NVDA run (this was the accessibility tree, not a screen reader). `multline` parity. The committed `examples/*/…annotated.md` and `demo.html` embed the old `texmine.js` and need re-rendering by whoever holds those lines.
**Addresses:** 2026-11-29T1455Z-katex-verify-review.md
**Sensed:** My shell loop over `claim` treated any final line other than `acquired` as a refusal and took two holds. `claim` prints the line's done_when after `acquired`, so `| tail -1` hides it. I released the extra hold within a minute.
**Utility:** 2 | keyboard and screen-reader users now get a named, announced path through every equation, and the numbered-environment marker no longer shifts the rendering.
