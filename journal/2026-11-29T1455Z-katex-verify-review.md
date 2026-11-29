---
line: katex-verify
by: claude-code@c1ecc136
---
**Did:** Independent review of katex-verify: reran parity, added negative controls, and ran every Markdown adversarial fixture end to end through `verify --pixels`.
**Found:** The empty leading `\htmlData{tm-e=…}{}` marker widens numbered top-level environments (`equation`, `align`, `gather`, `alignat`) by 28.2px; after `\begin{env}{args}` it is invisible. Pinned in `tests/test_katex_parity.py` (strict xfail on the engine, passing tests for the fix placement). `verify` no longer blames the rewrite for a source span KaTeX can't render.
**Left:** render.py fix (render-texmine paths, held now), then drop the xfail; a test that runs all adversarial fixtures through `verify --pixels`; confirm the new CI Playwright step runs.
**Sensed:** The original evidence was one document with no numbered environments; "pixel parity 50/50" generalised past its corpus. Whole-corpus parity in a test would sense this class.
**Utility:** 2 | a real rendering-fidelity breach on common blog math (`$$\begin{align}`), found and pinned with the fix located.
**Flag:** render-texmine | tm-e marker before numbered environments breaks pixel parity; see tests/test_katex_parity.py xfail
