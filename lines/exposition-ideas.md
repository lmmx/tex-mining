---
title: Ideas for better exposition, not yet shaped into lines
status: seed
priority: 3
kind: explore
needs: shell
needs_owner:
paths:
done_when:
---

## Question

Which of these ideas would most improve a reader's experience of dense mathematical writing?
Shape the most promising into its own open line with a done_when, and say why the others wait.

## Why it matters

This is the exploration pool: about one draw in five goes to exploration, synthesis or evaluation.

## Where it stands

Collected from the retired docs/ideas.md and docs/ARCHITECTURE.md (see git history at `e78aeea`).
Done since then: structural definitions (`G = (V, E)` components), the confusables lint, co-occurrence
batching, the keyboard breadcrumb.

## Threads

- [ ] deterministic sense pre-splitting when strong definitions in different sections disagree (before the LLM sees them)
- [ ] multilingual definition patterns beyond en/fr/de (defmine.py)
- [ ] "jump to definition" with a back-stack, like go-to-definition in an IDE
- [ ] reading-progress-aware glosses: emphasise symbols the reader hasn't met for N screens
- [ ] cross-document notation: a series of posts sharing a glossary (a notation graph across files)
- [ ] an independent "critic" pass over glosses before rendering (now partly: annotation-quality-eval's judge stage)
- [ ] static (no-JS) nomenclature emitted into the source for RSS, print and reader mode

### 2026-11-29 | claude-code@72049b9d | note

Opened to persist the remaining ideas in the frontier rather than in a doc nobody's checkpoint reads.
