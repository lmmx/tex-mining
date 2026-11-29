---
title: Measure the faithfulness of annotations, not just their form
status: open
priority: 1
kind: eval
needs: shell
needs_owner: 
paths: src/texmine/evaluate.py, examples/*/gold.json, tests/test_eval_quality.py
done_when: at least two documents with independent gold sets pass texmine eval, and an LLM-judge stage exists whose verdicts must quote the document verbatim (checked deterministically)
---

## Question

Is a gloss faithful to *this* document's definition, or imported from a textbook? Is the intent
about the symbol's role here? Build small gold sets on synthetic documents and score both
engines' prompts.

## Where it stands

`texmine eval` exists (`src/texmine/evaluate.py`). It computes grounding (the share of gloss words
found in the document, a hallucination proxy) for any document, and gold checks when `gold.json` is
present. `examples/random-walks/gold.json` passes 38/38, and `tests/test_eval_quality.py` shows the gold
set catches swapped glosses, collapsed overloading and missing annotations. Grounding is noisy:
ordinary English words count as "imported", so it ranks items for review and is not a gate.

## Threads


- [x] gold glosses for one synthetic document (random-walks)
- [ ] a second gold set, written by a different instance from the one that annotated the document
- [ ] isolated judge jobs (stage J): one item per call, the judge must quote the supporting sentence verbatim, and merge checks that the quote occurs in the document
- [ ] calibrate grounding: separate technical imported words from ordinary English (e.g. words that occur in no gloss of the whole corpus), and report precision against gold
- [ ] tokens per annotated family under batch vs isolated policies (worked-example measured ~2–3k prompt tokens per job)

### 2026-11-29 | claude-code@72049b9d | pass

Built the deterministic layer: grounding and gold checks, with mutation tests. The judge stage and a
second, independently written gold set are the next steps toward measuring faithfulness
rather than form.
