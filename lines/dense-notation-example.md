---
title: A second worked example with dense, unfamiliar notation
status: open
priority: 1
kind: eval
needs: shell, node
needs_owner: 
paths: examples/dense/
done_when: a second example document with at least 40 distinct non-builtin symbol families (at least 3 overloaded, at least 2 font collisions) is annotated end to end with committed state, texmine verify --pixels is green, and a gold set written by a different instance from the annotator passes texmine eval
---

## Question

Do the skills hold up where readers most need them: dense posts with unfamiliar notation (e.g.
information geometry, homological algebra, optimal transport, category-theoretic probability)?

## Why it matters

The random-walks example is gentle. The north star is exceptional exposition where notation is
the main obstacle, so the method has to be shown (and measured) there.

## Where it stands

Nothing yet. Write the document synthetically (no copied text); run the full pipeline per the skills.

## Threads

- [ ] write the synthetic document (aim for a real blog post's density and style)
- [ ] scan + lint; record lint findings as a note
- [ ] annotate stages 1–4 with isolated workers; merge; render; verify --pixels
- [ ] gold set by a *different* instance; texmine eval passes; record failures as threads elsewhere

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
