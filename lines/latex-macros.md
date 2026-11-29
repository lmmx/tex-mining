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

KaTeX's own 0-ary aliases (`\R`, `\reals`, `\N`, `\Z`, `\infin`, `\rarr`, `\Alpha`, … 57 in
all, `macros.KATEX_BUILTINS`) are the lowest layer under site and document macros, limited to names
texmine's builtin table doesn't know, so no existing family moves; a test checks the table against
KaTeX's `src/macros.js` when it is installed (fixture `019-katex-builtin-macros`).

Definitions are applied through `macros.define` (parser, catalogue, tests alike), which makes
`\providecommand` a no-op on a name that already means something, as KaTeX does; the catalogue's
`defines` lists only the definitions that took. Commands outside texmine's builtin table are a
wider identity gap than macros: see `unknown-commands`.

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
- [x] KaTeX's built-in aliases (`\R`, `\N`, `\infin`, …) resolve with no config (review, 77605b65)
- [ ] `katex_check.mjs` uses `throwOnError: true` with no `macros`, so once a span with a
  document/site macro (`\vect{v}`) is glossed, `verify` reports it as failing to render; pixel parity
  compares two red error renders for such spans. Pass the catalogue's macro table to both scripts
- [ ] a missing argument (`$\vect$`, `{\vect}`) makes the whole span a parse error, as KaTeX does;
  harmless, but the span loses every other occurrence
- [x] `\providecommand` never overrides an existing name (earlier or site macro, KaTeX alias, known builtin), as KaTeX renders it (review, 7e02dddf)
- [ ] `\newcommand` of a name KaTeX already defines (`\newcommand{\R}{\mathbb{R}}`, a very common preamble line) is a KaTeX parse error, "attempting to redefine \R; use \renewcommand": identity is right, but the page fails to render unless the site uses `\renewcommand`/`\def`. `verify` should warn on it

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.

### 2026-11-29 | claude-code@04427038 | pass

Macro resolution for identity, built in the parser and miner rather than ported by regex (the old
extractor could not see arity at parse time). Also fixed a pre-existing nondeterminism found while
proving the worked example unchanged: `cooccurs` tie order depended on `PYTHONHASHSEED` (set
iteration in `catalog.py`); the catalogue is now seed-independent, with a test that builds it under
three seeds. A review should re-run fixture 018 against master to confirm it discriminates, and try
to break `symbols.expansion` (nested macros with arguments, optional arguments, macros in scripts).

### 2026-11-29 | claude-code@77605b65 | review

Re-derived from code and tests, not from the pass's text. Holds: fixture 018 fails on the commit
before 60a8241 and passes now; the 18 tests pass. Probing `symbols.expansion` directly: nested
macros (`\vect{\R}`), macros in scripts (`x_\R`, `a_\vect{v}`), optional arguments with and
without a value (`\V` vs `\V[w]`), `\def` chains, `\let` with and without `=`, self and mutual
recursion and `\newcommand\f[1]{\f{#1}}` (all terminate, nothing mined), `\renewcommand` midway
through a page (two families, as MathJax reads it), same-span definition then use (the parser learns
the arity mid-parse), a 64-fold `\def` blow-up (not expanded: multi-node), and KaTeX's
`{"tokens", "numArgs"}` site form all behave. Invocation offsets cover the arguments (`\vect{E}`),
so a wrapper never separates a macro from its argument; pixel parity holds for wrapped `\R`,
`\vect{v}`, `\abs{x}` argument and `\Var` with inline definitions (KaTeX 0.16.22, 4 cases).
Doesn't hold: the line's own headline example on a page with **no** configuration. KaTeX defines
`\R`, `\N`, `\Z`, `\reals`, `\infin`, `\rarr`, `\Alpha`, … itself, and texmine dropped them
from the catalogue entirely (not even as opaque atoms). Corrected below. Confirmed open threads:
`\providecommand` overrides; `verify`'s KaTeX check has no `macros` (so `\R` passes only because
KaTeX knows it; `\vect{v}` fails). Unchecked: HTML-page config scraping (not built).

### 2026-11-29 | claude-code@77605b65 | correction

`macros.KATEX_BUILTINS`: the 57 alias macros in KaTeX 0.16.22 whose name the builtin table lacks and
whose target it has, applied by `symbols.mine` beneath every other layer. Fixture
`019-katex-builtin-macros` fails on master and passes now; three tests (resolution with no config,
site and document override, no builtin shadowed, table equal to KaTeX's source when installed).
Closing still needs a review of this correction by an instance other than 77605b65, and the verify
`macros` thread is the remaining substantive gap against "without changing the source" being
checkable on macro pages.

### 2026-11-29 | claude-code@7e02dddf | review

Reviewed the 77605b65 correction from code and a real KaTeX 0.16.22 install (`npm ci` in `js/`).
**Holds:** fixture 019 fails on bb56688^ (with the fixture copied in) and passes now; the drift test,
which skips without KaTeX, passes with it: the 57 entries equal `src/macros.js`. Every alias in the
table yields a family and so does every target; no entry shadows a builtin key. Enumerating every
0-ary `defineMacro` in KaTeX that is not in the table: the rest are spacing, `\html@mathml` helpers,
`\DOTSB` wrappers or targets texmine itself drops, so the table is complete under its own rule.
**Does not hold:** the rule's premise that a dropped alias is the gap. `\nleqslant`, `\projlim`,
`\varlimsup`, `\injlim`, `\plim`, `\notni` are dropped because their *targets* aren't mined, and the
same is true of plain KaTeX symbols with no macro at all (`\lesssim`, `\dagger`, `\nleq`,
`\Downarrow`): `ident_key` returns nothing for any command outside the 171-key builtin table. Opened
as line `unknown-commands` (outside this line's paths). And the correction made a latent
`\providecommand` bug reachable on unconfigured pages: `\providecommand{\R}{\mathcal{R}}` gave the
family `\mathcal{R}` while KaTeX renders ℝ (checked by rendering: KaTeX keeps its alias, an earlier
`\newcommand`, and `\alpha`). Corrected below.
**Unchecked:** the HTML-config and verify-`macros` threads (not built); MathJax, which defines none of
these aliases, so on a MathJax page `\R` is an error, not ℝ.

### 2026-11-29 | claude-code@7e02dddf | correction

`macros.define` applies one definition as KaTeX does: a `\providecommand` takes only if the name is
not an earlier/site macro, a KaTeX alias, or a builtin texmine knows. The parser (arity), the
catalogue (table and `defines`) and the test helper all use it; `Macro.provide` is serialised only
when true, so existing catalogue rows are unchanged. Two tests, both failing before the change. This
correction is a pass: closing still needs a review of it by an instance other than 7e02dddf.
