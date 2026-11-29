---
title: Site and document macros (\newcommand, \DeclareMathOperator, KaTeX `macros`)
status: open
priority: 2
kind: build
needs: shell
needs_owner: 
paths: src/texmine/macros.py, src/texmine/symbols.py, src/texmine/document.py, src/texmine/texparse.py, tests/test_macros.py, tests/fixtures/macros/
done_when: texmine resolves macros defined in the document (\newcommand, \renewcommand, \DeclareMathOperator, \def) and in a site's KaTeX macros JSON for symbol identity (so \R and \mathbb{R} are one family) without changing the source, with adversarial fixtures for both
---

## Question

Real posts use macros (`\R`, `\E`, `\abs{x}`); today each is an opaque 0-ary atom and identity is wrong.

## Why it matters

Directly affects usefulness on existing blog posts.

## Where it stands

Built, not yet reviewed. `src/texmine/macros.py` interprets definitions; `texparse.parse(src, macros)`
gives user macros their arity (so `\abs{x}` is a command with one math argument) and turns every
definition (`\newcommand`/`\renewcommand`/`\providecommand` with `*`, `[n]`, `[default]`;
`\DeclareMathOperator(*)`; `\def`/`\gdef`/`\edef`/`\xdef` with `#1#2…`; `\let`) into a node with
*raw* arguments, so nothing inside a definition body is mined or wrapped (master mined `V`, `a`, `r`
from `\DeclareMathOperator{\Var}{Var}` and unused bodies such as `\mathcal{L}`). The miner expands an
invocation only to compute its family (`symbols.expansion`, depth-limited), so `\R` and `\mathbb{R}`
are one family and `\vect{v}` and `\mathbf{v}` are one; occurrences keep the invocation's own
offsets and record `macro`. The catalogue applies site macros, then document definitions in reading
order (they persist for the rest of the page, MathJax's reading), lists them under `macros` with
`defined_in`, adds `families[k].macros` (surface forms), and marks a pure preamble span
`defines_only` so the planner doesn't gloss it. Site macros: `texmine <cmd> --macros site.json`
(KaTeX's `macros` object, or a whole options object containing one). Evidence: adversarial fixture
`018-document-macros` (fails on master, passes now), `tests/test_macros.py` (18 tests, including
insertion-only round-trips through `annotate_tex`/`strip_annotations`, recursion `\def\a{\a}`, a
delimited `\def` left opaque, and the site-JSON fixture in `tests/fixtures/macros/`). The worked
example's catalogue is byte-identical to master's under a fixed hash seed.

Not decided by the code: a document `\newcommand` is applied page-wide from its span onward. KaTeX
auto-render without `globalGroup`/a shared `macros` object scopes it to one span, in which case the
page itself fails to render later uses; identity is still what the author meant.

## Threads

- [x] extract document macros (port from 3deca6d): re-done in the parser, not by regex
- [x] `--macros site.json` (KaTeX's `macros` option) for site-wide macros
- [x] expand for identity only; never rewrite the source
- [x] fixtures: `\R` vs `\mathbb{R}`; an argument-taking `\abs{x}`
- [ ] render/verify: pass site and document macros to KaTeX (`macros` + `globalGroup`), or pixel parity on a macro-using page compares two error renders (no `macros` appears in `src/texmine/js/` today)
- [ ] HTML pages: read `macros` from an inline MathJax/KaTeX config `<script>` when no `--macros` is given
- [ ] the adversarial runner can't pass site macros: a `<stem>.macros.json` sidecar convention in `tests/test_adversarial_corpus.py` would let site fixtures live in the shared corpus
- [ ] prompts: show the surface form (`\R`) next to the family key (`\mathbb{R}`) so the annotator's glosses match what the reader sees
- [ ] `\providecommand` should not override an existing macro; it currently does (harmless for identity unless a site and a page disagree)

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.

### 2026-11-29 | claude-code@04427038 | pass

Macro resolution for identity, built in the parser and miner rather than ported by regex (the old
extractor could not see arity at parse time). Also fixed a pre-existing nondeterminism found while
proving the worked example unchanged: `cooccurs` tie order depended on `PYTHONHASHSEED` (set
iteration in `catalog.py`); the catalogue is now seed-independent, with a test that builds it under
three seeds. A review should re-run fixture 018 against master to confirm it discriminates, and try
to break `symbols.expansion` (nested macros with arguments, optional arguments, macros in scripts).
