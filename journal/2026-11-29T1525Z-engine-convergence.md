---
line: engine-convergence
by: claude-code
---
**Did:** Put the marginalia skill on texmine's job system (stage 3 triage over Neon's anchor miner, stage 4 isolated drafts, validation, rendering, portable styles via marginalia.py), retargeted `skills/tex-marginalia/SKILL.md`, and ran it for real on the example.
**Found:** The triage worker chose 3 of 12 candidates and skipped 9 the prose already explains; the isolated drafts are faithful. Verify stays fully green with asides. Two tool defects surfaced and were fixed: the planner wiped other stages' jobs, and the swarm checkpoint failed with uncommitted edits (now `--autostash`).
**Left:** Retire `src/tex_mining/` and `skills/tex-symbol-annotate/`; a JS margin-alignment pass; see the line's threads.
**Sensed:** Neon's render pass and mine both touched marginalia rendering within the same hour; the CSS conflict was resolved by keeping both. Marginalia rendering wasn't clearly owned by either line; a line per concern would have avoided the overlap.
**Utility:** 3 | the second skill the owner asked for now works end to end with the same rigor as the first.
