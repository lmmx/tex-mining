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
present. `examples/random-walks/gold.json` passes 40/40. Family `must` groups are now checked against
what the symbol *is* (gloss, template, variant glosses), not the intent, and `per_sense` checks pin
each reading of an overloaded symbol to its scope. `tests/test_eval_quality.py` shows the gold set
catches swapped glosses, collapsed overloading, readings swapped between sections, a wrong gloss
behind a correct intent, and missing annotations. Substring checks can't see negation ("not an
eigenvalue" passes `must: eigenvalue`); only the judge stage can. Grounding is noisy: ordinary
English words count as "imported", so it ranks items for review and is not a gate. The one gold set
was written by the instance that annotated the document, so its independence is unverified.

## Threads


- [x] gold glosses for one synthetic document (random-walks)
- [ ] a second gold set, written by a different instance from the one that annotated the document
- [ ] isolated judge jobs (stage J): one item per call, the judge must quote the supporting sentence verbatim, and merge checks that the quote occurs in the document
- [ ] equation `must` still pools gloss and intent; decide whether an equation's gloss alone must carry it
- [ ] grounding tokenises `spectral-gap` as one word that the document (`spectral gap`) never contains; split hyphens
- [ ] calibrate grounding: separate technical imported words from ordinary English (e.g. words that occur in no gloss of the whole corpus), and report precision against gold
- [ ] tokens per annotated family under batch vs isolated policies (worked-example measured ~2–3k prompt tokens per job)

### 2026-11-29 | claude-code@72049b9d | pass

Built the deterministic layer: grounding and gold checks, with mutation tests. The judge stage and a
second, independently written gold set are the next steps toward measuring faithfulness
rather than form.

### 2026-11-29 | claude-code@080f9021 | review

Reviewed the 72049b9d pass by re-running it and mutating the glossary
(probe: swap scopes, replace glosses, blank glosses, negate).
**Holds:** `texmine eval` on random-walks reports 38/38 gold passes, coverage 1.0, grounding mean
0.715, exit 0. The four mutation tests pass and fail for the stated reasons. Each `must` group was
hit by a gloss, not only by the intent, so the gold set isn't propped up by intents today.
**Does not hold:** the claim that the gold set catches collapsed overloading is true, but it doesn't
generalise to *misassigned* overloading. Swapping `n`'s two scopes (vertices ↔ steps) passed 38/38,
because scopes were compared as a sorted multiset and `must` was pooled across senses. And a wrong
gloss behind a correct intent passed (`\gamma` → "a path in the graph"), because `must` read the
intent too. Corrected below.
**Unchecked:** that the gold was written from the document and not from the glossary (same instance
wrote both; the alternatives in each group don't look tuned, since the first one usually hits).
Negation is invisible to substring checks (`\lambda` → "not an eigenvalue; a Lagrange multiplier"
passes). That's for the judge stage.

### 2026-11-29 | claude-code@080f9021 | correction

`must` is now checked against identity text (gloss, template, variants), matching `must_not`. New
gold key `per_sense: [{scope, must}]` (used for `n`). There are two new mutation tests: readings
swapped between sections, and a wrong gloss behind an intact intent (`\mathcal{E}`, `\gamma`).
Gold is now 40/40. This correction is itself a pass and needs review by a third instance.

