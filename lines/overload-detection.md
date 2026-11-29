---
title: Detect overloads the author announces in words
status: seed
priority: 1
kind: fix
needs: shell
needs_owner: 
paths: src/texmine/lint.py, src/texmine/catalog.py, src/texmine/plan.py
done_when: 
---

## Question

On a fresh document, the deliberate overload "Here $\pi$ reappears with a different meaning:
let $\pi$ also denote the *permutation* …" was missed by everything deterministic. Lint said
nothing about `\pi`. The plan batched it with seven others. Its second definition appeared only
under the item's `contexts`, not its `definitions`, so it got no flag and no anchor candidate.
Meanwhile lint warned that `\tilde{x}` is overloaded (one object, mentioned twice in
definitional sentences), and that `p`/`\tilde p` and `x`/`\tilde x` "share a letter" (accents,
not fonts): 4 of 9 warnings were noise.

## Why it matters

Isolation and the `ambiguity-boundary` aside both depend on the flag. An unflagged overload
goes to a batch worker with one definition in view, which is exactly the contamination
isolation exists to prevent. The trial worker split `\pi` correctly only by reading contexts.

## Where it stands

Evidence: `docs/trials/2026-11-29-cold-start-friction-log.md` F3, F5, F9, F20, on
`docs/trials/cold-start-score-diffusion.md`. The dense example's open thread (lint misses `g`
and `\tau` re-definitions) is the same class of failure.

## Threads

- [ ] definition mining: "let X also denote", "X reappears", "with a different meaning", "now write X for", and a second `let`/`denote` of the same symbol in a later section count as definitions, and as overload evidence
- [ ] plan: isolate any family with definitions in two sections (the flag, not frequency, should drive isolation)
- [ ] lint: demote accent-vs-plain "shares its letter" to info; don't call a symbol overloaded when its second "definition" is a mention
- [ ] definition ranking: `let`/appositive patterns ("noise level σ", "step size η") above `math=`/`component-of`; detect the post-noun appositive ("with step size $\eta$")
- [ ] adversarial fixture: an announced overload ("let $\pi$ also denote …") in a later section

### 2026-11-29 | claude-code@86f1e1f7 | note

Opened from the skill-cold-start trial.
