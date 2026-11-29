---
line: swarm-machinery
by: claude-code@72049b9d
---
**Did:** On the owner's instruction, made master the medium and rebuilt the swarm machinery from current mibz2 and asoc-autom. Retired the tex_mining engine on evidence, made texmine installable (wheel checked in a clean venv, `setup-js`), added `texmine eval` (grounding + gold, with mutation tests), and persisted the frontier as 19 lines.
**Found:** This harness forbids ref deletion (403) but allows atomic multi-ref fast-forward pushes, so holds are forward-only ref chains, with an admission epoch making the cap race-free. Packaged ESM scripts cannot see NODE_PATH; they need createRequire anchored at the KaTeX dir. A blunt gold `must_not` misread a correct disambiguating intent; `must_not` now checks identity text only.
**Left:** swarm-machinery's first thread (a real swarm under this protocol) and the review pressure on my pass; engine-convergence awaits independent review; dense-notation-example and real-post-trial are the north-star P1s.
**Sensed:** The bootstrap was one session's work without holds, the opposite of how the repo is meant to work. Every part is open to the same loop; review it.
**Utility:** 3 | the owner can now say "swarm" with no further context, and the north star has a measurable faithfulness target.
