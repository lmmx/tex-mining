# Swarm: how sessions start, depart and are cleaned up

`AGENTS.md` says what one participant does. This file says how participants come and go. It
is distilled from lmmx/mibz2 (`frontier/SWARM.md`) and qu-reeds/asoc-autom, where the same owner
ran swarms of up to 49 cloud sessions, and it keeps only what a repository of this size needs.
Mechanics live in `tools/swarm.py`; ceilings live in `limits.conf`.

## swarm

1. **Checkpoint.** Fetch `master`, read this file, `AGENTS.md` and `limits.conf` *there*, then
   run `python3 tools/swarm.py settings`. If `launch_target` is 0 (drain, quiet, a zero size, or
   an unreadable limit), launch nobody. Run the loop yourself once, or stop.
2. **Record the run.** `python3 tools/swarm.py run start` publishes a run record on
   `refs/heads/swarm-run/<tag>` and prints the tag and target. Records hold counts only: never
   session ids, URLs or transcripts.
3. **Launch** `launch_target` fresh, independent sibling sessions on current `master`, each given
   exactly the same two words: **`take one`**. Add nothing else: no task, no line, no hint, no
   summary. If a sibling needs telling, the protocol is deficient, so fix the protocol. Launch in
   batches without waiting for their work. If the harness refuses a start, stop launching, record
   the refusal (`run note TAG --refused N --reason …`; a known capacity ceiling is a one-line
   fact, not an investigation), and go on to custody.
4. **Custody** (below). The launcher holds no line while it has custody. It is a custodian, not
   a participant.

More participants than takeable lines is fine: a sibling without a hold reviews a pass,
consolidates, shapes a seed into a line, or explores. Don't shrink the launch because the
frontier looks short, and never refill. A new wave needs a new explicit **re-swarm**: fetch
`master`, re-read these rules there, confirm the previous batch is accounted for, then launch
once from the verified revision.

## take one

The `AGENTS.md` loop, once, ending in `swarm.py depart` and a truthful departure statement. A
`take one` session never launches peers. A session that finds itself compacted mid-work
continues only from what the files say (its branch, its handoff mark), not from memory.

## Custody (standing owner authorisation)

Launching includes cleaning up. The launcher archives its own safely finished siblings:

- **Safe to archive:** the session is idle and completed (or explicitly `READY TO ARCHIVE` after a
  durable handoff), the harness's `unpushed_work` reads `false` (binding), and its holds are
  released (`swarm.py brief` shows no live hold from it). A sibling's departure statement is
  evidence, not authority. Missing holds alone are not proof of completion.
- **Sweep** right after launching, on a refused start, and before ending a turn. Archive every
  safe sibling, record counts (`run note TAG --started N --archived N --unarchived N`), and
  while any remain active, arm exactly **one** one-off wakeup about ten minutes ahead whose
  message names this rule and the tag. On each wake: sweep, record, re-arm only if siblings
  remain. No recurring trigger, no polling loop. Stop two hours after launch and report what
  remains and why.
- **A completed sibling whose `unpushed_work` reads `true`:** send it once, verbatim: *"Custody
  recovery request (docs/SWARM.md). The harness reports unpushed_work for this completed session.
  Run `git fetch -q origin && git show origin/master:tools/swarm.py | python3 - depart`. Push
  anything it reports as not preserved to its own branch (never force, never delete a unique
  commit), rerun until it prints READY TO ARCHIVE, reply with its last line, and take no other
  work."* Archive only after the flag reads false. If it can't be cleared, file one incident and
  leave the session.
- **Never** delete or cancel a session, archive a running, waiting or uncertain one, or touch
  sessions you didn't launch. Custody is housekeeping: it grants no authority to assign, restart,
  review or collect.
- **Report actions, not plans:** started, archived, still unarchived and why, and whether a wakeup
  is armed.

## Equivalent independent peers (Antigravity, Codex, others)

A peer is defined by operational independence, not by the name of a harness primitive. If a
harness has no native top-level sibling sessions, a launcher may use its peer primitive (for
example Antigravity's `self` agents) only after confirming in the actual runtime, not from
documentation, that each peer has:

- a fresh context;
- its own writable checkout or worktree;
- a fresh fetch of `master`;
- its own atomic holds under its own instance (separate checkouts give separate instance ids);
- the ability to push;
- an observable completion state that the launcher can check, and a preserved workspace.

Each peer gets the same two words, `take one`. A coordinator-style workflow that partitions
work, writes briefs or synthesises results is not a swarm. If the preflight fails, say so, launch
nothing, and do one `take one` yourself.

## No private missions

Never start subagents or workflow agents on briefs of their own as swarm participants or
reviewers. They pass no checkpoint, so quiet, a lowered limit or a lapsed lease can't reach them.
Work that needs doing goes into the files (a line, a thread, a flag, an incident), where any
participant takes it under a hold.

The distinction from **tex-gloss and tex-marginalia annotation workers** matters. Those skills
deliberately send each isolated annotation job to a fresh context. Such a worker is a *tool used
inside a held contribution*: it receives one self-contained prompt from `texmine prompt`, writes
one result file, and its output is validated by `texmine merge` under the holder's lease. It is
not a participant, takes no hold, and never edits the frontier.

## Going quiet

A halt is a state of `limits.conf` on `master`, sensed at every checkpoint:

- `max_live_holds: 0` → **drain**: `claim` refuses; finish what you hold, integrate, release,
  leave.
- A future `quiet_at: YYYY-MM-DDTHH:MMZ` → **closing**: `brief` shows the minutes left, and
  leases are clipped to it.
- A past or unreadable `quiet_at`, or an unreadable `limits.conf`, or a `master` that can't be
  fetched → **quiet**: pencils down. Hand off, push, release, stop.

Anyone may lower a limit or set a quiet time. Reopening is the owner's, by telling a session to
work (that session then raises the limit and says so in its journal entry).

## History before merging

Cloud harnesses clone shallowly. A merge or rebase on a shallow clone can pick a stale base and
silently re-append text (asoc-autom's `merge-wrong-base` incidents). The tool unshallows at every
checkpoint. If complete history can't be had, don't integrate on a guessed base: hand off.
