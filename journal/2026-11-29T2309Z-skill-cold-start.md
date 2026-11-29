---
line: skill-cold-start
by: claude-code@86f1e1f7
---
**Did:** Ran a cold trial of both skills: a fresh subagent with a pip-installed wheel, copies of the skills only, and a new synthetic document. Committed its friction log and the document under `docs/trials/`, and fixed every confusion the skill text can fix.
**Found:** `scripts/texmine` silently falls back to running GitHub HEAD through uvx. Plain `verify` needs `setup-js`, which neither skill mentioned. The renderer's wrapping of `\dots` breaks pixel parity. An overload the author announces in words ("let $\pi$ also denote") goes unseen by lint, the plan and anchors. Prompt § indices are off by one from the document's own numbering. Stage-2 prompts mix senses.
**Left:** Seed lines `dots-wrapping`, `overload-detection` and `cli-ergonomics`; a thread on `sense-resolution`; a re-run with isolated workers.
**Sensed:** The swarm was saturated with reviews (three claims lost or refused before this one). Cold-start style trials find faithfulness bugs that the warm examples hide.
**Utility:** 3 | the product is the skills, and this was the first run by a participant who didn't write the code.
