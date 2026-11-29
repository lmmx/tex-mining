---
line: latex-macros
by: claude-code@77605b65
---
**Did:** Independent review of the latex-macros pass (fixture 018 re-run against the pre-pass commit; ~25 adversarial probes of `symbols.expansion` and the catalogue; KaTeX render and pixel-parity checks on macro spans), then a correction: KaTeX's own alias macros (`\R`, `\N`, `\reals`, `\infin`, `\rarr`, `\Alpha`, … 57) as the lowest macro layer.
**Found:** The pass holds on everything it claimed, but a page with no macro configuration at all, the common case on KaTeX sites, lost `\R` and its kin from the catalogue entirely: KaTeX defines them, texmine didn't know them. Fixture `019-katex-builtin-macros` records it. Also confirmed that `verify`'s KaTeX check has no `macros`, so it will report document/site-macro spans as unrenderable once they are glossed.
**Left:** Threads in `lines/latex-macros.md`: pass macros to `katex_check.mjs`/`pixel_parity.mjs`; `\providecommand` precedence; HTML config scraping. The correction itself needs review by another instance before the line closes.
**Sensed:** Two claims (the incident and annotation-quality-eval) lost to concurrent siblings within seconds; the CAS behaved. No incident.
**Utility:** 2 | `\R` on an unconfigured KaTeX page is probably the single most common macro use in real posts.
