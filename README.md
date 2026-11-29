# tex-mining

Cross-agent skills and a zero-dependency deterministic Python engine for
MutaGReP-style TeX/KaTeX symbol mining, grounded annotation, and contextual
marginalia.

## Why?

Dense mathematical prose loses readers when notation defined 30 paragraphs ago
reappears without a memory jog. Asking an LLM to "annotate every equation in
this document" directly is token-heavy, error-prone on TeX syntax, and prone to
drift and notation conflation.

`tex-mining` separates deterministic structure from semantic judgment:

- **Deterministic Python (`tex_mining`)** parses Markdown/HTML/LaTeX, builds a
  span-preserving TeX math AST, mines canonical symbols, detects bound dummy
  variables and potential notation overloading across sections, computes
  symbol-recall gaps, plans batched vs. contextually isolated work packets,
  validates annotations, and renders output idempotently.
- **Two portable Agent Skills (`skills/`)** guide any coding agent (Claude,
  Gemini/Antigravity, OpenAI Codex, etc.) through grounded annotation using
  idempotent `.tex-mining/annotations.jsonl` caches:
  1. [`tex-symbol-annotate`](skills/tex-symbol-annotate/SKILL.md) — Explorable
     symbol & equation glosses rendered as `sidecar` JSON, `tooltip` (`?`
     trigger, `trust: false` safe), `subspan` (KaTeX `\htmlData` per-symbol +
     enclosing equation exploration, `trust: true`), or zero-JS `inline` keys.
  2. [`tex-marginalia`](skills/tex-marginalia/SKILL.md) — Restrained,
     readability-anchored contextual commentary rendered as `tufte-html`
     sidenotes, collapsible `aside-block`s, or portable `markdown-admonition`
     callouts.

## Quickstart

Zero runtime dependencies (Python 3.10+ stdlib only):

```bash
# Install editable (optional — you can also run via PYTHONPATH=src python3 -m tex_mining)
pip install -e .

# 1. Mine a document deterministically
tex-mining mine path/to/post.md -o .tex-mining/catalog.json
tex-mining stats .tex-mining/catalog.json

# 2. Build batched + isolated work packets
tex-mining plan .tex-mining/catalog.json -o .tex-mining/plan.json

# (Agent annotates packets -> .tex-mining/annotations.jsonl)

# 3. Validate deterministically
tex-mining validate .tex-mining/catalog.json .tex-mining/annotations.jsonl

# 4. Render in your preferred display mode
tex-mining render .tex-mining/catalog.json .tex-mining/annotations.jsonl \
  --mode tooltip \
  --sidecar-out out/annotations.json \
  --assets-dir out/assets \
  -o out/post.annotated.md
```

## Installing the Skills

Each directory under `skills/` follows the portable `SKILL.md` standard and can
be symlinked or copied into your agent's skills folder (e.g., `.claude/skills/`,
`.agents/skills/`, or your Antigravity / Codex skills directory).

## Development & Tests

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full design rationale
and open review questions.
