---
line: adversarial-corpus
by: antigravity
---
**Did:** Seeded 17 synthetic adversarial fixtures (`tests/fixtures/adversarial/001..017`) with sibling `.expect.json` specs, added a parametrised cross-engine test harness (`tests/test_adversarial_corpus.py`), and fixed 8 real scanner/parser/nested-set bugs uncovered in `texmine` (`document.py`, `texparse.py`, `symbols.py`). Closed redundant PR #2 as consolidated onto the medium.
**Found:** On the 17-fixture corpus, `texmine` passes 16/17 (only `015-bound-dummy-variables` remains xfail) while `tex_mining` passes 8/17 (9 xfails documented in `tests/test_adversarial_corpus.py`). Key `texmine` bugs fixed: bare prose `<` swallowing math, `$5-$10` currency range eating parenthesized math, blank-line `$$` desync, inline `\text{$...$}` premature close, optional `[t]`/`[r]` and mandatory `{cols}` env args, nested set brace matching, CRLF/TOML frontmatter, and pre-rendered KaTeX HTML `<annotation>` extraction.
**Left:** Claim `engine-convergence` next to fold `tex_mining`'s distinct wins (bound-var tagging → fixes `015`, readability-bottleneck `anchors.py`, co-occurrence batch clusterer, anti-tautology checks) into `texmine`, plus settle the KaTeX `\htmlData` spacing claim via `katex-verify`.
**Sensed:** Clean hold/claim/sync flow; zero contention with `claude-code`'s `render-texmine` hold.
**Utility:** 3 | Hard cross-engine evidence now resolves the parser/scanner half of `engine-convergence` and catches 8 real parsing failures deterministically.
