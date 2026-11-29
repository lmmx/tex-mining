# tex-mining

**Agent skills for mining "intent" annotations of symbols/equations in mathematical writing (TeX/KaTeX) to improve clarity.**

Hover any symbol in a rendered equation and you are reminded what it is, why it matters to the
argument, and where it was introduced. Hover the sub-expression or equation around it for the
same, one level up. Where a reader is likely to stall, a short margin note helps.
[Screenshots](examples/random-walks/screenshots/) · [demo page](examples/random-walks/demo.html)

The method follows [MutaGReP](https://arxiv.org/abs/2502.15872)'s repository symbol mining,
carried over from code to mathematics.

- **Deterministic Python** does everything that doesn't need reading for meaning: finding math in
  Markdown/HTML (including pre-rendered KaTeX), parsing TeX with exact offsets, symbol identity
  (families, variants, script roles), standard notation, definition-sentence mining, counting,
  batching, validation, insertion-only rendering, and pixel-parity verification.
- **Inference** is used only for what this author means by a symbol and its role in the whole
  argument. It runs in self-contained jobs: batched where neighbouring symbols inform each other,
  isolated where they would contaminate each other.

## Install

```bash
pip install git+https://github.com/lmmx/tex-mining        # or: uv tool install git+https://github.com/lmmx/tex-mining
texmine setup-js                                          # optional (needs npm): KaTeX for verify, postrender, pre-rendered tooltips
```

Python ≥ 3.10, no Python dependencies. The skills (`skills/tex-gloss`, `skills/tex-marginalia`)
follow the Agent Skills format. Copy or symlink them into your agent's skills directory (Claude
Code `.claude/skills/`, Antigravity, Codex, …). Their `scripts/texmine` shim finds an installed
`texmine`, a checkout, or falls back to `uvx`.

## Use

```bash
texmine scan  post.md            # catalogue: spans, symbol families, definitions (no inference)
texmine lint  post.md            # notation hygiene: font collisions, confusables, used-before-defined
texmine plan  post.md            # jobs: symbols (stage 1), equations (2), aside triage (3), aside drafts (4)
texmine prompt post.md F001      # one self-contained prompt → an isolated worker → results/F001.json
texmine run   post.md --exec 'claude -p' --stage 1     # …or pipe every prompt through any LLM CLI
texmine merge post.md            # validate (actionable errors) → glossary.json
texmine render post.md --display tooltip,legend,asides    # insertion-only \htmlData → post.annotated.md
texmine verify post.md --pixels  # round-trip exact, spans preserved, KaTeX renders, pixel-identical
texmine eval  post.md            # faithfulness: grounding in the text, plus gold checks if gold.json exists
```

Your site's KaTeX must allow `\htmlData`
(`trust: (c) => c.command === '\\htmlData', strict: 'ignore'`). For sites that pre-render KaTeX
at build time with options you can't change, run texmine on the built HTML (postrender mode).
See [skills/tex-gloss/references/integration.md](skills/tex-gloss/references/integration.md).

## Evidence

- **Rendering fidelity:** `tests/test_katex_parity.py` shows that every wrapper shape (symbols,
  scripts, operators, display limits, the equation marker) renders pixel-identically to the
  original in KaTeX 0.16.22. `texmine verify --pixels` checks each document.
- **Source integrity:** stripping the annotations returns the source byte for byte (tested).
- **Faithfulness:** the worked example passes a hand-written gold set (`examples/random-walks/gold.json`),
  and mutation tests show the gold set catches swapped glosses, collapsed overloading and missing
  annotations (`tests/test_eval_quality.py`).
- **Robustness:** `tests/fixtures/adversarial/` holds hostile inputs (currency, code, entities,
  pre-rendered KaTeX, `\text{$…$}`, unicode math, …).

## How this repository develops

A coordinator-free swarm of agents works it, under [AGENTS.md](AGENTS.md) and
[docs/SWARM.md](docs/SWARM.md). The open work, its state and its history are in
[`lines/`](lines/README.md), [`journal/`](journal/README.md) and [`incidents/`](incidents/README.md).
Say **`take one`** to an agent for one contribution, or **`swarm`** to launch several. Design
rationale: [docs/design.md](docs/design.md).
