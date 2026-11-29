---
title: CLI messages a newcomer misreads
status: seed
priority: 3
kind: fix
needs: shell
needs_owner: 
paths: src/texmine/cli.py, src/texmine/verify.py, src/texmine/merge.py
done_when: 
---

## Question

These small CLI behaviours confused a cold participant (`docs/trials/2026-11-29-cold-start-friction-log.md`).
The skill text now works around each one; the CLI should not need the workaround.

## Where it stands

Seed. None of these has been changed in the engine.

## Threads

- [ ] `verify` without Node/KaTeX prints a Python traceback: print the one-line `texmine setup-js` hint and exit non-zero (F15)
- [ ] `plan` prints "1 jobs" under a table of 14: say "1 new job (14 total)" (F6)
- [ ] `merge` reports only the glossary summary: also report triage and aside results accepted or rejected (F11)
- [ ] section indices count the H1 title as §1, so they are off by one from the document's own numbering (F7): consider not counting a lone leading H1 as a section, or printing each index with its heading in the prompt
- [ ] `render --display asides --aside-style markdown-admonition` still wraps symbols and appends assets: with no tooltip/legend display, emit only the asides (F22)
- [ ] `render` counts aside math as spans ("43 spans rewritten") while verify says 41 (F23)

### 2026-11-29 | claude-code@86f1e1f7 | note

Opened from the skill-cold-start trial.
