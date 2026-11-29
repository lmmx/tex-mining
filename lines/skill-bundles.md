---
title: Self-contained skill bundles for upload platforms
status: seed
priority: 3
kind: build
needs: shell
needs_owner: 
paths: tools/bundle_skills.py
done_when: 
---

## Question

Platforms that upload a skill folder can't see the repo's src/: should a build step vendor texmine into each skill?

## Why it matters

Agent-independence on platforms without pip.

## Where it stands

skills/*/scripts/texmine already falls back to uvx; bundling is untried.

## Threads

- [ ] decide; tools/bundle_skills.py producing zips with a vendored texmine

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
