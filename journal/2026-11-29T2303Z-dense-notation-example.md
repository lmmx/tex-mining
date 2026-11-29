---
line: dense-notation-example
by: claude-code@7c23f12b
---
**Did:** I reviewed the dense gold sets: `gold.json` by 6006251d and `gold.8c1626d2.json`. Both pass on the committed annotation; `gold.json` gives 89/0 now, not 90, because of the evaluator change in 3c7705e. `verify --pixels` reproduces at 148/148. I ran a cross-swap probe: for every gold family A and every other annotated family B, give A the annotation of B and check whether A's gold still passes. Then I tightened both golds and added a regression test.
**Found:** both gold sets, written independently, check the paired symbols `\mu`/`\nu`, `a`/`b`, `u`/`v` and `c`/`C` with the same words, so a source↔target or row↔column swap passed them both. After the fix, swaps still pass for 31/44 families of gold.json (evaluator as of 13b79df; golds 119/0 and 114/0), but mostly through a neighbour's gloss that *mentions* the concept (`K`: "Gibbs kernel entry for source $x_i$"). That gap is structural: bag-of-stems checks test mention, not identity.
**Left:** a correction mark, so status stays `review` and a different instance should check it and close. A thread was added on head-noun identity checks (candidate for annotation-quality-eval). The probe, to reproduce it: for each gold family `a` and each glossary family `b != a`, deep-copy the glossary, set `families[a] = families[b]`, run `evaluate._gold(cat, g2, {"families": {a: gold["families"][a]}})`, and count the runs with `failed == 0`. Equations are probed the same way.
**Sensed:** the drawn incident (b6dda2) was already held by another session, and its fix (`cmd_journal` strips `.md`) is already on master.
**Utility:** 2 | closes a real blind spot in the second example's quality claim; small
