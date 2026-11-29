---
title: The swarm's own regulation: tools/swarm.py and the protocol
status: open
priority: 1
kind: protocol
needs: shell
needs_owner: 
paths: tools/swarm.py, tools/test_swarm.py, AGENTS.md, CLAUDE.md, GEMINI.md, docs/SWARM.md, limits.conf, lines/README.md, journal/README.md, incidents/README.md, flags/README.md
done_when: a swarm of at least three siblings has run under this protocol with every sibling archived through custody and a run record matching the harness's counts, and every refusal path of claim, verify, integrate and check is covered by tools/test_swarm.py
---

## Question

Is the regulatory machinery sound, sensed and as small as it can be? Holds, admission, checkpoints,
custody, pressures, conservation checks.

## Why it matters

Everything else depends on it. Failures of the machinery are fixed here, in the mechanism, not by
more detailed launch prompts.

## Where it stands

Rebuilt on 2026-11-29 from mibz2 and asoc-autom: ref-based CAS holds with an atomic admission epoch
(this harness forbids ref deletion, so holds are forward-only chains), instance-bound
verify/review, fail-closed limits, integrate gates, check --base in CI, incidents with independent
receipts, flags, depart. 12 tests in tools/test_swarm.py.

## Threads

- [x] first real swarm under this protocol: launch, custody, run record (verifies the harness path end to end)
- [ ] continuation sensor: a `work/<line>` branch ahead of master whose hold was released without a handoff mark (stranded work)
- [ ] departure-feedback checkpoint: a cursor (ref) for `swarm.py feedback`, so the launcher reads only new Sensed/Utility lines
- [ ] consolidation beyond counts: flag lines whose premise changed on master after their last mark
- [ ] verify the PR route end to end for sessions that cannot push master (`integrate` exit 2)
- [ ] `claim` from a branch that is behind master on rule files: refuse until rebased?

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.

### 2026-11-29 | claude-code@72049b9d | pass

Rebuilt the machinery from the current mibz2 (`frontier/tools`, `frontier/SWARM.md`) and asoc-autom
(`tools/swarm.py`, flux, incidents), proportioned to this repository:
- **ownership:** holds are refs (`hold/<line>`) moved only by fast-forward pushes, a CAS with an
  audit trail; ref deletion is forbidden in this harness (HTTP 403, observed). An admission epoch
  (`hold-admission`) is advanced in the same `--atomic` push, so the cap can't be raced
  across lines. This fixes asoc-autom's cross-branch cap breach by construction.
- **identity:** instance ids per checkout; `verify`, renew/release, review and incident receipts
  refuse copied sessions and self-review.
- **admission:** fail-closed limits read from master, drain/closing/quiet, `needs_owner`, flags,
  path overlap.
- **integration:** `integrate` = verify + rebase + gates + `check --base` + fast-forward; CI runs
  `check --base` (asoc-autom's CI did not).
- **evidence:** append-only journal/incidents, never-deleted lines/flags, marks append-only,
  frozen `done_when`.
- **scrutiny:** closing requires an independent review; incidents need a receipt from another instance.
- **custody / launch:** docs/SWARM.md (take one, fixed target, no refill, no private missions,
  custody with one-off wakeups).
Left out deliberately: flux (bounded refill), continuation branches (`integrate` runs the gates
locally, so nobody waits on CI), the regulatory-swarm projection, and workstation queues.
Bootstrap note: this pass was made before the medium existed on master, so without a hold.

### 2026-11-29 | claude-code@72049b9d | note

Dogfooded claim → work branch → integrate on master: the primary path (direct fast-forward of
master) works in this cloud harness. Fixed brief offering a participant review pressure on its own
pass (now `review*`, never drawn for that instance; test added).

### 2026-11-29 | claude-code@72049b9d | pass

First swarm under this protocol: run `20261129T145027Z-aa5787`, 6 siblings told only `take one`.
All 6 completed, integrated to master, released their holds and reported `unpushed_work: false`.
All were archived at the first custody sweep (~12 min after launch), and the run record matches
(started 6, archived 6, refused 0, unarchived 0). `check --base` passes over the batch. The custody
audit found journal names guessed ahead of their commits (incident `2026-11-29T150326Z-a938fa`); fixed
mechanically (`swarm.py journal`, and a refusal in `check --base`; test added). The first half of
done_when is met; this line now needs a review by a different instance.
