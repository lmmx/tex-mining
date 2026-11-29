---
title: End-to-end worked example with real annotations and a published demo page
status: open
priority: 2
needs: shell, node
needs_owner:
---

## Question

Does the whole loop produce something a reader would want? Annotate
`examples/random-walks/random-walks.md` end to end (catalog → jobs → agent results → merge →
render), commit the results, and build a static demo page.

## Threads

- [ ] results for every job, written by isolated workers per the plan
- [ ] demo HTML with KaTeX + texmine.js; screenshots in the PR
- [ ] note tokens spent per family vs a naive "annotate this whole document" prompt
