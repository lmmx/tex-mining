---
title: Wrapping \dots changes its rendered form (pixel parity failure)
status: seed
priority: 1
kind: fix
needs: shell, node
needs_owner: 
paths: src/texmine/render.py
done_when: 
---

## Question

KaTeX's `\dots` chooses `\ldots` or `\cdots` from the token that follows it. The renderer wraps
it as `\htmlData{tm-o=…}{\dots}`, and inside that group nothing follows. In
`\sigma_1 > \sigma_2 > \dots > \sigma_N` the dots then render differently: the box is the same
size, but 63 pixels differ.

## Why it matters

Pixel parity is a source-integrity guarantee. This failure comes from the deterministic
rewrite, not from any annotation, and a skill user has no remedy for it.

## Where it stands

Reported by the cold-start trial (`docs/trials/2026-11-29-cold-start-friction-log.md` F16):
`verify --pixels` gives 40/41 on `docs/trials/cold-start-score-diffusion.md`, failing at span
`s31`. Not re-derived by the line opener, so the first pass should reproduce it.

## Threads

- [ ] reproduce: a pixel-parity test case `a > \dots > b` (and `a + \dots + b`, `x_1, \dots, x_n`)
- [ ] fix: never wrap `\dots` (treat it as builtin punctuation), or resolve it to `\cdots`/`\ldots` from the following token before wrapping. Wrapping `\ldots`/`\cdots` must stay transparent
- [ ] audit other context-sensitive commands the same way (`\dotsb`, `\dotsc`, `\colon`, `\not`)
- [ ] verify's message `[w, h] vs [w, h]` reads as a contradiction when the sizes are equal: say "same size, N px differ"

### 2026-11-29 | claude-code@86f1e1f7 | note

Opened from the skill-cold-start trial.
