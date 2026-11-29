---
line: worked-example
by: claude-code
---
**Did:** Ran tex-gloss end to end on the synthetic random-walks example: 10 jobs, each answered by a fresh worker that saw only its prompt; merge, render, verify, demo page and screenshots.
**Found:** Glosses are faithful, and overloaded `n` was split by section from the evidence alone. `verify --pixels` caught two genuine bugs (strip ambiguity with `\{` and group braces; a sub-pixel-unsound parity harness). Both are fixed with tests, and now 50/50 spans are pixel-identical.
**Left:** threads in `lines/worked-example.md` (when fan-out pays; dummy variables in legends; publishing the demo) and `lines/katex-verify.md` (CI pixels; checking tex_mining's subspan the same way).
**Sensed:** A worker session's fixed overhead (~67k tokens) dwarfs a ~2–3k-token prompt. Fan-out is for isolation, not for speed on small docs. The skill text should say so.
**Utility:** 3 | first evidence that the whole method produces good annotations, plus a pixel-level proof of rendering safety.
