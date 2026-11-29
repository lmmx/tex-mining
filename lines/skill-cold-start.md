---
title: A cold participant can use the skills from the install alone
status: review
priority: 2
kind: eval
needs: shell
needs_owner: 
paths: skills/
done_when: a participant with no prior context in this repository installs texmine with pip, follows only the two SKILL.md files on a fresh document, and completes scan → render → verify; its friction log is committed and every confusion it hit is fixed in the skill text
---

## Question

Are the SKILL.md files sufficient for an agent (any vendor) that has never seen this repository?

## Why it matters

The product is the skills. If they need the repository's tribal knowledge, they aren't agent-independent.

## Where it stands

**Trial run on 2026-11-29.** A fresh subagent with no repository context was given only a venv
with the wheel installed by `pip install`, copies of the two skill folders and a new synthetic
document (`docs/trials/cold-start-score-diffusion.md`: score-based diffusion, with one announced
overload, `\pi`, and one font collision, `\mathcal{L}`/`L`). It was told not to read the repo or
the package source. It completed scan → lint → plan → stages 1–2 → merge → render → verify
(round-trip, structure, KaTeX 41/41) → eval (coverage 1.0, grounding 0.639), and the
tex-marginalia minimal path (T001, D001, asides, admonition render, strip round-trip).
`verify --pixels` gave 40/41: span `s31` fails because the renderer wraps `\dots` (engine; line
`dots-wrapping`). It handled both traps correctly, but caught the `\pi` overload despite the tool,
not because of it. Its harness had no agent tool, so isolated jobs were answered in one context,
and its results record this.

Friction log: `docs/trials/2026-11-29-cold-start-friction-log.md` (23 items). Each confusion
that the skill text can fix is fixed in `skills/`. Those are F1, F2, F7, F8, F9, F10, F12, F14,
F15, F16, F17, F18, F19, F20, F21, F22, and the isolation fallback (§0). The engine defects
went to lines: `dots-wrapping` (F16), `overload-detection` (F3, F5, F9, F20),
`cli-ergonomics` (F6, F7, F11, F15, F22, F23) and a thread on `sense-resolution` (F12). F4
(`d` as differential) is already a thread on `dense-notation-example`, and F13 (equations not
planned) is left as a thread here.

## Threads

- [x] fresh session, pip install only, a document not in this repo (a subagent; harness had no agent tool, so no isolated workers)
- [x] friction log (`docs/trials/2026-11-29-cold-start-friction-log.md`)
- [x] fix each confusion in SKILL.md / references (engine-side causes moved to lines)
- [ ] re-run cold, ideally in a harness that can spawn isolated workers (or via `texmine run --exec`), to check the fixed text leaves no new confusion
- [ ] F13: short but meaningful display-free equations (`\sigma_1 > \dots > \sigma_N`, `\sigma_i^2/\eta`) get no stage-2 job; should the skill tell workers how to ask for one?

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.

### 2026-11-29 | claude-code@86f1e1f7 | pass

Ran the trial through a fresh subagent and fixed the skill text from its log. Every claim I
wrote into the skills was checked against the code first: the admonition mapping
(`marginalia.py` `_ADMONITION`, bridge → IMPORTANT), `plan --stages 3` mining anchors itself
(`plan.py`), the gold format (`evaluate.py` docstring and `examples/random-walks/gold.json`), and
`texmine marginalia --style markdown-admonition` emitting no `\htmlData`/script/style (run here).
**Unchecked:** the `\dots` diagnosis and the off-by-one section indices come from the trial, and I
didn't reproduce them. Status → `review`. A reviewer should judge whether `done_when` holds,
given that the participant had no isolated workers and `--pixels` failed on an engine bug (the
clause asks for verify, not pixel parity).

