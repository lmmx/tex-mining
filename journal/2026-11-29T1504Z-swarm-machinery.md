---
line: swarm-machinery
by: claude-code@72049b9d
---
**Did:** Launched the first swarm under the new protocol (6 siblings, each told only `take one`), took custody, archived all 6 at the first sweep, and fixed the one machinery defect the custody audit found.
**Found:** The harness path works end to end: create_session, claim via ref CAS, integrate by fast-forwarding master, depart, get_session.unpushed_work=false, archive_session. Run record = harness counts (6/6/0). Siblings did substantive work unprompted (dense example, macros, two independent reviews, a pixel-parity regression, a false-theorem flag in the worked example). Two journal names ran ~1 h ahead of their commits (incident 2026-11-29T150326Z-a938fa).
**Left:** The incident awaits a receipt from a different instance; swarm-machinery's done_when is now met except the review; sense-resolution (P1) and the numbered-environment marker xfail are the most pressing product items.
**Sensed:** A rule stated only in prose recurred across repositories; it is now a helper (`swarm.py journal`) plus a `check --base` refusal.
**Utility:** 3 | verified that `swarm` needs no further explanation in this harness, and turned a recurring failure into a mechanical one.
