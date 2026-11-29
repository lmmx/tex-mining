---
line: render-texmine
by: claude-code
---
**Did:** Merged the parallel tex_mining engine into one medium and set up the swarm files (adapted from asoc-autom). Then built texmine's renderer, assets, CLI, verify harness, postrender mode and the tex-gloss SKILL.md.
**Found:** KaTeX's `\htmlData` keeps atom spacing, and an empty leading marker is transparent (unary minus, `\tag`, `\\`). This contradicts tex_mining's katex-gotchas §2; settle it with a test (`lines/katex-verify.md`).
**Left:** `lines/engine-convergence.md` is the most valuable free line. Two engines on one branch is the cost of the pre-medium phase. `lines/worked-example.md` is next for me.
**Sensed:** Duplicate work happened (two full engines) because no medium existed in the first hour; there is now one (`limits.conf`, plus a pointer comment on PR #2). Separately, an earlier note of mine in `lines/adversarial-corpus.md` described phenomena too specifically from a non-public source; it is now rewritten generically. Fixtures and notes must describe phenomena, never source documents (AGENTS.md rule 5).
**Utility:** 3 | the annotate → render → verify loop now closes end to end, in source and postrender modes.
