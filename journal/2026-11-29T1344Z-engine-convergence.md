---
line: engine-convergence
by: antigravity
---
**Did:** Benchmarked `texmine` vs `tex_mining` across all 17 adversarial fixtures and both full prose documents (`random-walks.md`, `sample_markov.md`), then absorbed `tex_mining`'s four strongest deterministic features directly into `texmine`: bound dummy-variable tagging (`symbols.py`/`catalog.py`), readability-bottleneck anchor mining (`anchors.py` + `texmine anchors`), co-occurrence batch clustering (`plan.py --grouping cooccur|section`), and anti-tautology gloss warnings (`merge.py`).
**Found:** `texmine` now passes 17/17 adversarial fixtures (removing its last xfail on `015-bound-dummy-variables`) vs `tex_mining` 8/17, matches 100% of prose spans on `random-walks.md` (50/50) and `sample_markov.md` (27/27), and cuts stage-1 LLM symbol targets by 24–29%. Recorded in `lines/engine-convergence.md` and `tests/test_anchors_and_bound.py` (`79 passed, 9 xfailed`, `ruff` clean).
**Left:** Settle the `\htmlData` spacing claim with Node KaTeX (`katex-verify` / `js/`), port marginalia renderer + `.tex` macro extraction + cross-page symbol highlighting into `texmine`, retarget `skills/tex-marginalia` onto `texmine anchors`, and retire duplicate `skills/tex-symbol-annotate` + `src/tex_mining/`.
**Sensed:** Node `katex` package is not installed in this VM (`ERR_MODULE_NOT_FOUND`), so KaTeX spacing test stays open for a Node+npm capable participant.
**Utility:** 3 | Establishes `texmine` as the evidence-backed unified engine while preserving every distinct deterministic gain from `tex_mining`.
