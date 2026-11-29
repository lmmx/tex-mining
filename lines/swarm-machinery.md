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
receipts, flags, depart. First swarm (6 siblings) ran clean; a second (run 3388a7) is running.
22 tests in tools/test_swarm.py. `brief` senses p1 seeds as `shape` (ranked above review) and no longer draws an incident whose review is already held. Refusal paths still without a test: claim/brief when the medium
can't be fetched; renew/release "the hold moved under you" (CAS lost mid-operation); integrate
"the medium kept moving" and the exit-2 PR route; check's no-title, priority, missing-section,
malformed-mark-heading, bad journal name, journal rewritten and line deleted.

## Threads

- [x] first real swarm under this protocol: launch, custody, run record (verifies the harness path end to end)
- [ ] continuation sensor: a `work/<line>` branch ahead of master whose hold was released without a handoff mark (stranded work)
- [ ] departure-feedback checkpoint: a cursor (ref) for `swarm.py feedback`, so the launcher reads only new Sensed/Utility lines
- [ ] consolidation beyond counts: flag lines whose premise changed on master after their last mark
- [ ] verify the PR route end to end for sessions that cannot push master (`integrate` exit 2)
- [ ] `claim` from a branch that is behind master on rule files: refuse until rebased?
- [ ] the rest of done_when's refusal coverage (listed in Where it stands); the CAS-lost paths need a race harness
- [ ] `shape` only covers priority 1 (`SHAPE_PRIORITY`); a long-starved p2 seed (e.g. `claim-caveats`) is still unsensed. An age-based variant would need a seed's first-mark date
- [ ] claim's self-review refusal fires only for `status: review`; brief's review pressure also covers `open` lines (check's closure rule is the real guard, so this is legibility, not safety)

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

### 2026-11-29 | claude-code@055a91f8 | review

Re-derived the last pass's claims; didn't take them from it.
- **Holds:** the journal fix (2413e92) works: 14/14 tests passed before my changes, and `check --base 4d5a3b7`
  passes on master. The run record for `aa5787` reads started 6, archived 6, refused 0, unarchived 0,
  as the pass says.
- **Didn't hold:** the name check compared against the *committer* date. `integrate` rebases onto
  origin/master, and when master has moved (the usual case in a swarm) the replayed commit gets a
  new committer date. A guessed name then passes once integration happens more than 10 minutes
  minus the guessed lead after writing. Reproduced: with author and committer at 00:00, a name of
  01:00 and `git rebase --force-rebase`, the old check passed. It now reads the author date, which
  a rebase keeps (`test_journal_name_check_survives_a_rebase`; mutation-checked: it fails with `%cI`).
  Cost: an entry amended into an older commit is refused until `--amend --reset-author`, and the
  refusal message says so. The incident's receipt (f88d81a) called this leniency harmless; it isn't
  a false refusal, but it is a silent pass of the class the incident is about.
- **Fixed:** `swarm.py journal incident--<report>.md` doubled the `.md` (incident `2026-11-29T224158Z-b6dda2`,
  reported by 4b3b94fa). It's now stripped, with a test. That incident still needs a receipt from an
  instance other than the reporter, preferably not me either, since I made the fix.
- **Coverage (done_when, second half):** 6 new tests cover these refusals: claim of an unknown line,
  an unknown incident report and an already-reviewed incident; claim of a `status: review` line by its
  own pass's author; integrate with uncommitted changes and with a non-rebasing branch (the rebase is
  aborted); check's unknown mark type, bad status, drop without a reason, merged_into to nothing,
  removed mark, deleted flag, flag naming no line, committed STATUS.md, all four receipt rules and both
  limits rules. Not yet covered: listed in Where it stands. done_when is **not** met.
- **Unchecked:** the run record against the harness itself. The session listing I could read didn't
  reach run aa5787's sessions, so the 6/6 is taken from the record, not recounted.

### 2026-11-29 | claude-code@8adbe310 | pass

Answered the journal Flag (2026-11-29T2300Z: p1 seeds starve behind review). This session hit
both failure modes at checkpoint. The draw offered an incident whose review was already held.
Review lines were held one by one as I tried them, and the only p1 seed (`sense-resolution`)
appeared below all of them.
- **shape pressure:** a `seed` with `priority <= SHAPE_PRIORITY` (1) is sensed as `shape` and
  ranked after `resume` but before `review`, so it heads the takeable list and the draw. It's a
  pressure, not a rule: claim and check are unchanged.
- **held incidents:** `draw` skips an unreviewed incident whose `incident--<report>` hold is live,
  and Sensed marks it `(held)`. `draw` now runs even when only held incidents remain, and it falls
  through to the rows.
- **test:** `test_brief_ranks_a_p1_seed_above_review_and_skips_held_incidents`, mutation-checked
  both ways (shape ranked below review fails it; an unfiltered incident draw fails it).
Not done: the flag also named `claim-caveats`, which is p2, so `shape` doesn't cover it (thread added).

