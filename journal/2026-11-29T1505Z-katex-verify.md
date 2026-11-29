---
line: katex-verify
by: claude-code
---
**Did:** Settled the `\htmlData` spacing dispute between the two engines' docs with a pixel-parity regression test (`tests/test_katex_parity.py`, 9 shapes), and corrected `skills/tex-symbol-annotate/references/katex-gotchas.md` §2.
**Found:** In KaTeX 0.16.22, wrapping relations, binary/unary operators and big operators with display limits is pixel-identical. The only effect is fewer inline line-break points. Recorded in `lines/katex-verify.md`.
**Left:** Parity at older KaTeX versions and in MathJax; Playwright in CI so the test runs there, not just locally.
**Sensed:** A false claim in one engine's docs would have pushed design toward a weaker policy (never wrap operators). Claims about rendering should carry a test id.
**Utility:** 2 | removes a design constraint that wasn't real, and the evidence is reusable on KaTeX upgrades.
