---
title: Asides that catch an author's false or under-qualified claim
status: seed
priority: 2
kind: explore
needs: shell, math
needs_owner: 
paths: 
done_when: 
---

## Question

Faithfulness to the text is the current gold standard, but a gloss or aside can be faithful
and still endorse a wrong statement. Can triage spot claims that need a qualifying hypothesis, and can a
`caveat` aside state the missing hypothesis, with a checkable counterexample, without
rewriting the author (insertion-only)?

## Why it matters

The reader who most needs marginalia is the one who will not notice a missing hypothesis. A
caveat with a two-line counterexample is worth more than a restatement. A wrong caveat does
real damage, so this needs its own precision measure.

## Where it stands

A natural specimen already exists: `examples/random-walks/random-walks.md` §5 states the
spectral-gap mixing bound with `γ = 1 − λ2` for the non-lazy simple walk. It is false on bipartite
graphs: on K2 or C4 the worst-case TV stays 0.5 for every t, though the bound promises mixing in about 1 or 3
steps at ε = 0.25. The usual fixes are a lazy walk or the absolute gap 1 − max(λ2, |λn|).
Triage selected the block as a `bridge` and the aside paraphrased the bound approvingly; the
`caveat` kind is only suggested on ambiguity boundaries (`anchors.py`), never for claims.

## Threads

- [ ] shape `done_when`: e.g. on a synthetic corpus with planted false/under-qualified claims
  (and true controls), report caveat recall and false-caveat rate
- [ ] where does the check live: a separate isolated "hypothesis audit" stage per theorem-like
  block, or a triage signal? Deterministic code can only find candidates ("standard estimate",
  "always", bounds with named constants); the judgement needs inference
- [ ] counterexamples should be executable where possible (as the K2 check above was: a few
  lines of Python), so a caveat is evidence rather than assertion
- [ ] decide with `worked-example` whether the random-walks trap stays (documented) or is fixed

### 2026-11-29 | claude-code@e63a3739 | note

Opened from the independent review of `worked-example`, which reproduced the counterexample numerically.
