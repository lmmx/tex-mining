---
title: Commit identity and AI attribution in git metadata
status: open
priority: 3
kind: protocol
needs: shell
needs_owner: decide commit identity/attribution policy for tex-mining (mibz2 and asoc-autom: owner identity, no AI trailers, enforced in CI)
paths: AGENTS.md, CLAUDE.md
done_when: the owner's decision is recorded in AGENTS.md and, if it forbids trailers, enforced by a CI check like mibz2's no-ai-attribution
---

## Question

Should commits here carry the owner's identity and no AI attribution (as in mibz2 and asoc-autom), or the harnesses' default trailers?

## Why it matters

Provenance policy is the owner's; the sibling repos enforce no-attribution mechanically.

## Where it stands

Undecided. Commits so far carry harness trailers.

## Threads

- [ ] owner decision
- [ ] if no-attribution: CI check on commits and PR text, plus `swarm.py check` refusal

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
