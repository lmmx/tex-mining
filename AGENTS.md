# AGENTS.md: conventions for any coding agent working in this repo

This file is the canonical agent instruction file. `CLAUDE.md` and `GEMINI.md` point here.

## What this repo is

- `src/texmine/`: the deterministic engine (stdlib-only Python ≥ 3.10). **No third-party
  runtime dependencies.** A skill must be runnable anywhere `python3` exists.
- `skills/*/SKILL.md`: agent skills (Agent Skills format: YAML front matter `name`,
  `description`, then instructions). They orchestrate `texmine` and tell the agent where
  inference is needed.
- `js/`: optional Node helpers (KaTeX rendering, visual parity). They are used only by
  `verify` and `render --mode postrender`.
- `tests/`: pytest. `tests/fixtures/adversarial/` collects hostile inputs; add to it freely.

## Ground rules

1. **Determinism first.** Do not add LLM calls for anything Python can decide (identity,
   counting, location, standard notation, validation). Keep inference only where text
   must be read for meaning. If you think something needs inference, say why in the PR.
2. **Insertion-only rewriting.** Annotated output must equal the input once every inserted
   wrapper is removed. `tests/test_render.py::test_roundtrip_strip` enforces this; never
   weaken it.
3. **No silent mis-parse.** On doubt, raise `TexParseError` and skip the span (it gets
   reported). A missed tooltip is fine; a corrupted equation is not.
4. **Agent-neutral wording** in skills: say "spawn an isolated worker / subagent", not a
   vendor-specific tool name. Vendor specifics go in `skills/*/references/agents.md`.
5. **Don't put private source material in fixtures.** Write synthetic fixtures that
   reproduce the *phenomenon*, not the text.
6. Run `ruff check . && pytest -q` before pushing. `ruff format` is not enforced yet.

## Swarm protocol

Adapted from [qu-reeds/asoc-autom](https://github.com/qu-reeds/asoc-autom) (itself distilled
from [lmmx/mibz2](https://github.com/lmmx/mibz2)). **No participant directs another, and the
files are the only shared state.** There is no inbox: the owner relays nothing, and nobody
needs to be messaged. What needs doing is sensed from the files.

**The medium** is the one branch named in [`limits.conf`](limits.conf) (`medium:`).
Everyone reads and writes it. Work pushed to any other branch is invisible to the swarm. If you
started elsewhere, merge your branch into the medium (don't rebase other people's commits) and
continue there.

**The loop**

1. **Read the state.** `python3 tools/swarm.py brief` fetches (a *checkpoint*), then shows the
   live holds, the free lines and a draw. With no shell: `limits.conf`, `holds/`, the front
   matter and last `###` mark of each `lines/*.md`, and the newest `journal/` entries.
2. **Hold one thing.** `python3 tools/swarm.py claim <line> --by <kind>`. Only a printed
   `acquired` is a hold. Opening a new line, adding a fixture to the adversarial corpus, or
   writing a journal entry needs no hold. Editing code that a held line owns does.
3. **Work.** Commit small and `python3 tools/swarm.py sync` at least every ten minutes. Each
   sync is a checkpoint: if `limits.conf` dropped to 0, your hold was taken over after it
   lapsed, or this file changed, that is where you find out.
4. **Leave marks**, all in one contribution: the code/tests; a dated mark in the line
   (`### 2026-11-29 | <kind> | pass`) with "Where it stands" and "Threads" brought up to date;
   one `journal/` entry (format in `journal/README.md`).
5. **Release and go.** `python3 tools/swarm.py release <line> --session <S>`; check the push
   landed; nothing that matters may live only in a context window.

**Reviewing** (what an adversarial participant does best) is a mark too: hold the line, check
its consequential claims against the code and a reproducible test, and record what holds, what
doesn't and what remains unchecked. Add a failing fixture first, with an
`xfail(strict=True)` test if you are not fixing it yourself. Fixing an xfail = removing it.

**Stopping.** Anyone may lower `max_live_holds` (0 = drain). Raising it is the owner's call.
`python3 tools/swarm.py status` writes `STATUS.md` from the files.
