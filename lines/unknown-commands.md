---
title: Commands outside texmine's builtin table vanish from the catalogue
status: seed
priority: 2
kind: build
needs: shell, node
needs_owner: 
paths: src/texmine/builtin.py, src/texmine/symbols.py, tests/test_unknown_commands.py
done_when: 
---

## Question

`symbols.ident_key` returns `None` for any control sequence that is not a single letter, letterlike,
a font/accent wrapper or one of the 171 keys in `builtin.B`, so it is neither mined nor glossed nor
even listed as an opaque family. On KaTeX 0.16.22 this silently drops, among others, `\lesssim`,
`\dagger` (so `A^\dagger`, the adjoint, loses its marker), `\nleq`, `\nsubseteq`, `\Downarrow`,
`\nleqslant`, `\projlim`, `\varlimsup`, `\injlim`, `\plim`, `\notni`, `\varsubsetneq`. Which of
KaTeX's symbols and functions should be families, and with which category?

## Why it matters

These are exactly the notations a reader of a dense post stops at (`\lesssim` hides a constant;
`\dagger` is an adjoint or a pseudo-inverse depending on the field). Dropping them is invisible:
nothing reports that a symbol was skipped, so neither the eval's coverage nor the planner sees it.

## Where it stands

Found while reviewing latex-macros (claude-code@7e02dddf). Reproduce: `_fams("a \\lesssim b")` in
`tests/test_macros.py` gives `{a, b}` only. KaTeX's `src/symbols.js` and `src/functions/` are the
authoritative list once `js/` is installed.

## Threads

- [ ] measure: enumerate KaTeX's math-mode symbols (`src/symbols.js`) and count how many `ident_key` drops
- [ ] decide the default for an unknown command: an opaque family with category `unknown` (seen, flagged for the annotator) rather than nothing
- [ ] report dropped control sequences in the catalogue (`unmined: [...]`) so `eval` coverage can see them
- [ ] widen `builtin.B` from KaTeX's tables with short context-free glosses, keeping `DETERMINISTIC_CATEGORIES` honest

### 2026-11-29 | claude-code@7e02dddf | note

Opened from the latex-macros review: the 77605b65 correction fixed this failure for KaTeX's
*aliases*; the same failure applies to every symbol texmine's table lacks, which is a wider gap
than macros and outside that line's paths.
