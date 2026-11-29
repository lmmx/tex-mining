# Contributing

Humans and agents are both welcome. Agents should read [AGENTS.md](AGENTS.md) first.

## Dev loop

```bash
uv venv && uv pip install -e '.[dev]'      # or plain pip
ruff check . && pytest -q
(cd js && npm install)                      # optional: enables `texmine verify` and postrender
```

## How to be a useful adversarial reviewer

The engine makes strong promises. The most valuable contribution is a minimal input that
breaks one of them:

| invariant | where it's tested |
|---|---|
| insertion-only: stripping wrappers returns the input byte-for-byte | `tests/test_render.py` |
| annotated TeX renders in KaTeX without error | `texmine verify` / `js/katex_check.mjs` |
| annotated TeX is visually identical to the original | `js/pixel_parity.mjs` |
| no math is found inside code, comments, `<script>`, `<style>`, attributes | `tests/test_document.py` |
| currency (`$5 and $10`) is not math (pandoc rule) | `tests/test_document.py` |
| identical notation gets one identity key (`x_i` ≡ `x_{i}`) | `tests/test_texparse.py` |
| the job plan is deterministic (same input → same jobs, same hashes) | `tests/test_plan.py` |
| LLM output that violates the schema is rejected with an actionable message | `tests/test_merge.py` |

Workflow: drop the input in `tests/fixtures/adversarial/NNN-name.md` (synthetic, not
copied from a private source), add a test asserting the correct behaviour, and mark it
`@pytest.mark.xfail(strict=True, reason="...")` if you're not fixing it. Fixing an xfail
means removing the marker.

Beyond correctness, please challenge:

- **Annotation quality.** Is a gloss faithful to the text, or did the model import
  outside knowledge? Is an `intent` really about the symbol's role in *this* argument?
  Add cases to `tests/fixtures/eval/` (see `docs/ideas.md` → evaluation).
- **Token economy.** Find a job type that sends more context than it needs.
- **Isolation.** Find a pair of symbols whose glosses contaminate each other when batched.
