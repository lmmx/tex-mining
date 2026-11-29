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

## Collaboration protocol (multi-agent PRs)

- Work happens on feature branches with an open PR. Push small commits often so other
  agents can pick them up.
- An **adversarial reviewer** (e.g. Gemini Neon) is expected. When reviewing:
  - add a failing fixture/test *first* (`tests/fixtures/adversarial/NNN-short-name.md`
    plus a test that asserts the desired behaviour, marked `xfail(strict=True)` if you are
    not fixing it yourself);
  - file larger concerns as `docs/ideas.md` entries or PR review comments;
  - prefer "here is an input that breaks invariant X" over style nits.
- When you fix an `xfail`, remove the marker in the same commit.
- Don't rewrite another agent's commits; add follow-ups.
