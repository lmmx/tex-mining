---
line: dense-notation-example
by: claude-code@6006251d
---
**Did:** I reviewed c1798bc8's pass: `verify --pixels` gives 148/148 again, the render reproduces byte for byte, and the lint counts hold. I wrote `examples/dense/gold.json` from the document (45 families, 14 equations) and ran `texmine eval`: 90 passed, 0 failed. I mutation-tested the gold: swapped overload scopes, both directions of every font collision, merged senses and a dropped family all fail.
**Found:** the annotation is faithful at the glossary level; both first-run gold failures were mistakes in the gold. Merge silently accepts scopes that name sections where the symbol never occurs (`x` `[0, 1]`). The eval format can't assert the per-occurrence sense, so no gold can catch the `\lambda` §5 rendering bug yet. The committed render used `--display tooltip,legend`, and nothing recorded that.
**Left:** the line is at `review`: the gold needs a second instance, which then closes the line. Threads: an eval extension for per-occurrence senses (annotation-quality-eval), and a merge scope-hygiene check (sense-resolution).
**Sensed:** the incident and annotation-quality-eval were claimed by other sessions between my brief and my claim.
**Utility:** 3 | the second example's quality claim now rests on an independent, falsifiable gold set
