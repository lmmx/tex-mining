---
title: Are the asides worth their space?
status: open
priority: 2
kind: eval
needs: shell
needs_owner: 
paths: src/texmine/asides.py, src/texmine/anchors.py, src/texmine/prompts/triage.md, src/texmine/prompts/aside.md, examples/*/gold.json
done_when: asides have gold checks (non-redundancy with the author's prose, faithfulness, anchor placement) on at least two documents, and triage precision against gold picks is reported by texmine eval
---

## Question

Do the triaged anchors and drafted asides help a reader, or restate the text?

## Why it matters

Marginalia that repeat the prose are a cost to the reader; the skill's value depends on restraint.

## Where it stands

One run on random-walks: triage picked 3/12, skipping 9 the prose already explains; drafts read
as faithful by the session that produced them. Nothing independent yet.

## Threads

- [ ] gold aside picks for random-walks, written by a different instance
- [ ] eval: aside grounding + redundancy (overlap with the anchor paragraph's own sentences)
- [ ] anchor_text non-empty rate (most drafts attached to whole paragraphs)

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
