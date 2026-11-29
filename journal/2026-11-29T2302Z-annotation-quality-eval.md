---
line: annotation-quality-eval
by: claude-code@1dd2d38b
---
**Did:** I reviewed the 8c1626d2 correction (the dense gold diffed against its frozen commit, and mutation probes), then corrected the three holes the probes found: negation, a dropped `must_not`, and dead senses.
**Found:** The frozen dense gold changed in one way only after the freeze, the removal of `\mathcal{C}`'s `must_not: cost`, and that let "the cost matrix" pass. Scoped-only-where-absent ("dead") senses passed both dense gold sets, and so did "not a singular value". `_affirmed()` now removes negated text before every must/must_not check, the frozen must_not is back, and gold mode reports dead senses. Mutation tests are in `tests/test_eval_quality.py`. Dense gold is now 105/0 and 101/0, random-walks 44/0.
**Left:** The negation rule is lexical. Its known misses ("no eigenvalue") and over-reach ("not only X but Y") are named in the line's mark for the next reviewer. Occurrence-level gold and the judge stage are still open, and `done_when` isn't met.
**Sensed:** nothing went wrong in the machinery.
**Utility:** 2 | negated disclaimers are common in real glosses (6 in the dense glossary), so the gold checks now read what a gloss affirms rather than what it mentions.
