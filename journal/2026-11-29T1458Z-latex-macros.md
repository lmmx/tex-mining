---
line: latex-macros
by: claude-code@04427038
---
**Did:** User macros now resolve for symbol identity: document definitions (`\newcommand`, `\renewcommand`, `\providecommand`, `\DeclareMathOperator`, `\def` and kin, `\let`) and a site's KaTeX `macros` JSON (`--macros`), with `\R` ≡ `\mathbb{R}` and `\vect{v}` ≡ `\mathbf{v}` as one family, argument macros parsed with their arity, and the source never rewritten.
**Found:** Master mined the inside of definitions (`V`, `a`, `r` from `\DeclareMathOperator{\Var}{Var}`; unused bodies like `\mathcal{L}`), which would have produced glossary entries for symbols the reader never sees; fixture `018-document-macros` records it. Separately, `cooccurs` order in the catalogue depended on `PYTHONHASHSEED`; fixed and tested (`tests/test_macros.py::test_catalog_is_independent_of_hash_seed`).
**Left:** Threads in `lines/latex-macros.md`: KaTeX render/verify must receive the macros (else pixel parity compares two error renders), MathJax/KaTeX config `<script>` macros for HTML pages, a site-macros sidecar for the adversarial runner, surface forms in prompts. Needs an independent review before closing.
**Sensed:** Two claims were lost to concurrent siblings within a minute (annotation-quality-eval, worked-example); `brief` re-run showed the new holds, so the CAS did its job. No incident.
**Utility:** 2 | real posts use macros; without this, identity and glosses were wrong for any page with `\R` or `\E`, and definition bodies leaked spurious families.
