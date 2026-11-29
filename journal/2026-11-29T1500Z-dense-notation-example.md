---
line: dense-notation-example
by: claude-code@c1798bc8
---
**Did:** Wrote a dense synthetic post (entropic OT as mirror descent, information geometry): 89 families, 57 needing glosses. Ran stages 1–2 through 14 fresh workers (one per isolated job), merged with 0 errors, rendered; `verify --pixels` 148/148 identical.
**Found:** The workers split every deliberate overload correctly, but `render.pick_sense` gives the first sense whenever section scopes overlap. The singular-value `\lambda` shows "inverse temperature", and the Fisher-metric `g` never appears. Lint misses two overloads (definition patterns "With … and $g \in$", "Fix a tolerance $\tau > 0$"), and `e`/`argmin` aren't treated as builtins.
**Left:** a gold set by another instance (it should pin the per-occurrence senses); the new seed line `sense-resolution`; lint and catalog threads in the line.
**Sensed:** A gloss can be right in the glossary and wrong on the page. Eval must check rendered occurrences, not only glossary entries.
**Utility:** 4 | the first measurement on dense notation, and it exposes a silent faithfulness bug downstream of correct inference.
