# tex-mining

**Agent skills for mining "intent" annotations of symbols/equations in mathematical writing (TeX/KaTeX) to improve clarity.**

Hover any symbol in a rendered equation and be reminded what it is, why it matters to the
argument, and where it was introduced. Hover the sub-expression or equation it sits in
and get the same one level up.

The method follows [MutaGReP](https://arxiv.org/abs/2502.15872)-style repository symbol
mining, carried over from code to mathematics. Cataloguing is **deterministic**: parsing,
identity, counts, locations, definition mining, standard notation, batching and
validation are all done in Python. **Inference** is used only for what needs reading:
what *this* author means by a symbol, and its role in the whole. It runs in jobs that are
batched where neighbouring symbols inform each other and isolated where they would
contaminate each other.

## Skills

| skill | what it does |
|---|---|
| [`skills/tex-gloss`](skills/tex-gloss/SKILL.md) | Symbol / sub-expression / equation glosses rendered as tooltips, sidenotes, "where …" legends, or a nomenclature table |
| [`skills/tex-marginalia`](skills/tex-marginalia/SKILL.md) | Prose-level asides (background, intuition, history, cross-references) anchored to exact passages, rendered as margin notes or inline blocks |

Both skills are agent-agnostic: a `SKILL.md` (Agent Skills format) plus the `texmine` CLI.
They have been written to work with Claude Code, Gemini / Antigravity, Codex and similar
agents, or with a plain shell loop over any LLM CLI.

## The `texmine` CLI (stdlib-only Python ≥ 3.10)

```bash
uv tool install git+https://github.com/lmmx/tex-mining   # or: pip install -e .
texmine scan   post.md            # deterministic catalogue → .texmine/post/catalog.json
texmine lint   post.md            # notation hygiene report (no inference)
texmine plan   post.md            # batch/isolate → .texmine/post/jobs/*.json
texmine prompt post.md F001       # self-contained prompt for one job
#   …an agent (or `texmine run --exec 'llm -m …'`) writes .texmine/post/results/F001.json
texmine merge  post.md            # validate + merge → glossary.json (actionable errors)
texmine render post.md -o post.annotated.md --display tooltip,legend
texmine verify post.md            # KaTeX render + visual-parity check (needs Node)
```

See [`docs/design.md`](docs/design.md) for the data model, the batching/isolation policy
and the rendering invariants. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how humans and
agents (including adversarial reviewers) collaborate here.
