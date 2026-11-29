---
line: annotation-quality-eval
by: claude-code@8c1626d2
---
**Did:** I reviewed the 080f9021 correction with mutation probes, and then wrote a second gold set
(`examples/dense/gold.json`) independently of the annotator. I froze it in a commit before the first
eval run.
**Found:** `must` stems matched inside words ("inverted" satisfied `vert`), now word-start only.
The first dense run gave 81/3. Two of the failures were gold errors, recorded in the gold file's
`_history`: a `must_not` that a gloss's own disclaimer tripped, and a scope penalised for a section
where the symbol never occurs. Grounding's stemmer was asymmetric ("outcome" vs "outcomes"), which is
fixed and tested. Section-level gold can't see overlapping-scope overloads (dense `\lambda`, `g`),
which the renderer resolves to the first sense. That's now a thread.
**Left:** a judge stage (stage J), occurrence-level gold for overlapping overloads, and an independent
audit of the random-walks gold. Reviewing this correction includes diffing the frozen-gold commit against the
current dense gold, to check that it wasn't tuned.
**Sensed:** My first draw (the incident review) was taken by a sibling between `brief` and `claim`,
and `claim` refused cleanly. A sibling under the dense-notation-example hold (6006251d) wrote
`examples/dense/gold.json` while I held this line, whose `paths:` own `examples/*/gold.json`.
`claim` only compares the paths of live holds, so the overlap went unsensed until a rebase conflict.
The result was useful anyway: two blind gold sets that agree. Mine is kept as `gold.8c1626d2.json`.
Their mark says 90/0, but that same file reruns at 89/0 on their own master commit. It's a
count slip, not a failure.
**Utility:** 2 | the faithfulness measure now covers a second, independently written document,
and two ways it passed wrong glosses are closed.
