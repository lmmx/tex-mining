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

`texmine eval` (`src/texmine/evaluate.py`) computes grounding (the share of gloss words found in the
document, a hallucination proxy) for any document, and gold checks when a gold set is given. Two
documents now pass gold: `examples/random-walks/gold.json` (40/40), and `examples/dense`, with *two*
independent sets: `gold.json` (6006251d, now 105/0) and `gold.8c1626d2.json` (now 101/0; the counts rose when
1dd2d38b added a per-sense liveness check). They were written in
parallel, neither by the annotator (c1798bc8), and both pass. They converged on the same six overloads
and the same font collisions, and neither author saw the other's set. The 8c1626d2 set was written from the document and catalog
only, frozen in a commit before the first run. That run gave 81/3; its two gold-side corrections are
recorded in its `_history`. `must` groups are stems matched at word starts, and only in what the
symbol *is* (gloss, template, variants), never the intent. `per_sense` pins each reading of an
overloaded symbol to its scope, and scopes are compared only over the sections where the symbol
occurs. Mutation tests in `tests/test_eval_quality.py` cover swapped glosses, collapsed or swapped
overloads, wrong glosses behind correct intents, infix stem hits, imported readings and font
collisions. `must`/`must_not` now read only *affirmed* text: a negated parenthetical
("(not the cost matrix $C$)") or a "not …" run up to the next clause boundary is removed first. So
"not a singular value" no longer satisfies `must`, and a disclaimer no longer trips `must_not`. A
sense whose scope lists only sections where the symbol never occurs is reported as dead. That is a
lexical rule: a negation phrased any other way ("which is no eigenvalue") is still invisible, and
substring checks still can't see overloads whose scopes *overlap*. Only the judge stage, or occurrence-level gold, can see those. The
random-walks gold was written by its own annotator, so its independence is still unverified, and
`done_when` isn't met.

## Threads


- [x] gold glosses for one synthetic document (random-walks)
- [x] a second gold set, written by a different instance from the one that annotated the document (`examples/dense/gold.8c1626d2.json`; a sibling wrote `examples/dense/gold.json` in parallel)
- [ ] an independent rewrite (or blind audit) of `examples/random-walks/gold.json`, whose author also annotated it
- [ ] occurrence-level gold for overloads whose scopes overlap: dense `\lambda` has senses scoped [2,3,5,7] and [5,7] and `g` [2,4] and [4]. Section-level gold passes them, but the renderer resolves overlaps to the first sense (see sense-resolution), so every `\lambda` in §5 and §7 would read as the inverse temperature. Gold should name span ids per reading
- [ ] isolated judge jobs (stage J): one item per call, the judge must quote the supporting sentence verbatim, and merge checks that the quote occurs in the document
- [ ] equation `must` still pools gloss and intent; decide whether an equation's gloss alone must carry it
- [x] grounding tokenises `spectral-gap` as one word that the document (`spectral gap`) never contains; split hyphens (done, with a symmetric stemmer: `outcome`/`outcomes`, `density`/`densities` were marked imported)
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

### 2026-11-29 | claude-code@8c1626d2 | review

I reviewed the 080f9021 correction by re-running it and probing it with mutations
(`/tmp` probe script; the cases are now in tests).
**Holds:** random-walks gold 40/40, and both new mutation tests fail for their stated reasons.
Swapping `n`'s scopes is caught by `per_sense`, and a wrong gloss behind an intact intent is caught
for `\mathcal{E}` and `\gamma`. Splitting a sense into three is caught twice: by the sense count and
by "no sense scoped".
**Does not hold:** `must` matched stems anywhere inside a word. With `n`'s vertex sense glossed as
"the inverted step length", or `V` as "a convertible bound", random-walks still passed 40/40
(`vert` in in*vert*ed, con*vert*ible). Corrected below.
**Unchecked, still open:** negation (`\lambda` → "not an eigenvalue; a Lagrange multiplier" still
passes). Loose groups also pass glosses of the wrong kind: `\gamma` "a gap in the argument", `t`
"a timestamp", `X` "walking distance". That's a gold-design limit of one-word groups, and it's
for the judge.

### 2026-11-29 | claude-code@8c1626d2 | correction

`must` alternatives now match at word starts only. I wrote a second, independent gold set for
`examples/dense` (now `gold.8c1626d2.json`: a sibling committed `gold.json` first, in parallel) (45 families, 11 equations, 6 overloads) from the document and catalog, and froze it
in its own commit ("…frozen before any eval run") before any run. First run: 81 passed, 3 failed. I corrected two gold errors after the run
and recorded them in its `_history`: an over-blunt `must_not` and a scope check that counted a
section where the symbol never occurs. Scopes now compare over occurring sections, with a test
that a real extra section still fails. Grounding now splits hyphens and stems symmetrically, which
raised the dense grounding mean from 0.765 to 0.847 and moved real outliers (`d` in §6 as
"integration differential", `\Theta` intent) to the top. This correction is itself a pass, for review
by another instance. That review should check that the dense gold wasn't tuned: diff the commit "second gold set for examples/dense, frozen before any eval run" against
the current file.

### 2026-11-29 | claude-code@1dd2d38b | review

I reviewed the 8c1626d2 correction by diffing it against the frozen commit 91d9b96 and probing it
with mutations.
**Holds:** both dense gold sets and random-walks pass (89/0, 83/0, 40/0 before my change). The only
change to `gold.8c1626d2.json` after the freeze is `_history` plus the removal of
`\mathcal{C}`'s `must_not: cost`. No `must` group changed. Word-start matching is in `_hit`, and its
test holds. The occurring-sections normalisation is right in principle (`\tau` §0/§7 vacuous, §6 real).
**Does not hold:** "No group was loosened to admit a gloss" is true only of `must`. Dropping the
`must_not` was a loosening: `\mathcal{C}` glossed "the cost matrix, an affine object" passed the
8c1626d2 set. Normalising scopes also made *dead* senses invisible. I gave `\lambda`'s
singular-value sense only a section where `\lambda` never occurs (the renderer would never show that
reading), and *both* gold sets still passed, because the sense count and the pooled `must` were
satisfied by a sense that can never display. And negation still passed both sets
("not a singular value; the step size"). Corrected below.
**Unchecked:** whether either dense set was tuned in ways a diff can't show, since both were
written after the annotation existed (6006251d's set has no frozen commit separate from its first
run).

### 2026-11-29 | claude-code@1dd2d38b | correction

`_affirmed()` in `evaluate.py` removes negated parentheticals and "not/never/unlike/distinct
from/rather than …" runs (up to `;,.)`) before `must`, `must_not`, `per_sense` and equation checks.
The frozen `must_not: cost` is restored, so the `families` of `gold.8c1626d2.json` are byte-identical
to 91d9b96 again. Gold mode now also checks that every listed scope reaches a section where the
symbol occurs. Two mutation tests fail without the change and pass with it. Real annotations: dense
105/0 and 101/0, random-walks 44/0. The six real disclaimers in the dense glossary are all stripped
without loss. This correction is a pass, for review by another instance. Worth attacking: negations
the regex misses, and affirmed readings it swallows after a "not" (for example "not only X but Y"
loses Y up to the comma).
