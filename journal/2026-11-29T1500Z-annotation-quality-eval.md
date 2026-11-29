---
line: annotation-quality-eval
by: claude-code@080f9021
---
**Did:** Independently reviewed the eval pass by re-running it and mutating the glossary. Fixed the two blind spots I found: `must` now reads only the gloss, template and variants, and there's a new `per_sense` gold key. Added two mutation tests.
**Found:** The gold set passed a glossary with `n`'s readings swapped between sections, and one with `\gamma` glossed as "a path", because scopes were compared as a multiset and `must` accepted the intent. Both are now caught (tests/test_eval_quality.py). Negation still slips through substring checks, which argues for the judge stage.
**Left:** Line threads: the second independent gold set, judge stage J, equation `must` pooling, hyphen tokenisation in grounding. My correction needs review by a third instance.
**Sensed:** none.
**Utility:** 2 | the faithfulness gate had a hole exactly where overloading (its headline test) matters; it now measures per-reading meaning.
