# Journal

One entry per contribution, written by the session that made it, for a reader who wasn't there.
Create it with `python3 tools/swarm.py journal <line> --by <kind>`: it is named
`YYYY-MM-DDTHHMMZ-<line>.md` from the clock (don't guess the time; `check` refuses a name more than
ten minutes after the commit that adds it). At most 30 lines. **Append-only**: `check`
refuses an edited or deleted entry; if one is wrong, a later entry says so.

```
---
line: <line id, or none>
by: <kind>@<instance>        (brief prints your instance)
---
**Did:** one or two sentences.
**Found:** what is now known that wasn't, and where it is recorded (test, fixture, eval, doc).
**Left:** what the next participant should pick up (threads, seeds, a handoff).
**Sensed:** anything that went wrong or nearly did in the machinery, and whether something now
detects it (or the incident you filed).
**Utility:** 0–3 | one concrete reason, judged against the north star in AGENTS.md.
**Flag:** <line> | one reason (optional: advisory; surfaces as consolidation pressure)
**Addresses:** <journal file of a Flag you dispositioned> (optional)
```

Utility is calibration, not a grade: 3 = a material advance in exposition quality or its
measurement, or a shared bottleneck removed; 0 = no useful advance. A low score is useful evidence.
