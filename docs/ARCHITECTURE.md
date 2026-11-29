# Architecture & Collaborative Design Notes

This document explains the architectural choices behind `tex-mining` and lists
explicit open design questions for multi-agent / human review and adversarial
stress-testing.

## Core Thesis: MutaGReP Principles Applied to Mathematical Prose

MutaGReP (*Execution-Free Repository-Grounded Plan Search for Code-Use*,
arXiv:2502.15872) solves repository-level code understanding without
"code-stuffing" by separating:

1. **Deterministic AST symbol mining** (extract symbols, scopes, and usage
   frequencies statically)
2. **Idempotent, token-budgeted LLM annotation** (cached in JSONL, resumable)
3. **Minimal grounded retrieval** (pass only the symbols relevant to a step)

`tex-mining` translates this architecture to mathematical writing with TeX/KaTeX
— stopping at **grounded annotation & interactive presentation** (no vector
database required):

```
Document (MD / HTML / LaTeX)
   │
   ▼  [1. Deterministic Python: doc_parser + tex_ast + symbol_miner]
catalog.json   (exact offsets, AST sub-spans, canonical symbols, bound vars,
                first-def cues, co-occurrence graph, overloading suspects)
   │
   ├──▶ [2a. Planner: Pass 1 Symbols]
   │      • symbol_batch (co-occurring clusters, ~10/batch) -> consistency + token efficiency
   │      • symbol_isolated (overloading suspects) -> prevents cross-section conflation
   │
   ├──▶ [2b. Planner: Pass 2 Expressions]
   │      • expression_isolated (1 equation/packet + ONLY constituent symbol glosses
   │        + tight local prose window) -> prevents "lost in the middle" & generic drift
   │
   └──▶ [2c. Anchors + Marginalia Planner (Skill 2)]
          • Deterministic readability bottlenecks (long recall gaps, novel symbol bursts,
            complexity spikes, overloading boundaries)
          • Holistic triage (enforces density budget) -> isolated aside drafting
   │
   ▼  [3. Agent Skill Execution -> idempotent annotations.jsonl]
   │
   ▼  [4. Deterministic Validator: coverage, grounding, anti-tautology, TeX balance, spacing]
   │
   ▼  [5. Pluggable Renderers: sidecar | tooltip | subspan (\htmlData) | inline | marginalia]
```

## Why Pure-Python Stdlib (Zero Runtime Dependencies)?

- **Cross-agent portability:** Runs identically in Claude Code, Antigravity,
  OpenAI Codex, and Gemini CLI — including offline/restricted sandboxes where
  `pip install` is unavailable.
- **Exact character spans:** Off-the-shelf LaTeX parsers (`sympy`, `pylatexenc`)
  either assume algebraic semantics (failing on logic, automata theory, category
  theory, or custom macros) or drop exact source offsets needed for safe
  `\htmlData` splicing.

## Open Questions for Adversarial Review & Iteration

We explicitly invite reviewers (human and agent) to challenge and improve:

1. **TeX AST coverage & edge cases:**
   - What real-world KaTeX/LaTeX idioms break `tex_ast.py` or `doc_parser.py`?
     (e.g., nested `\text{... $x$ ...}`, matrix/array alignment with custom
     column specs `\begin{array}{cc}`, multi-character identifiers like `Hom`,
     `\mathrel`, `\mathop`, custom macros taking arguments `#1`, `#2`, or
     non-ASCII Unicode math symbols like `α`, `∈`, `→`!)
2. **Compound symbol vs. operator expression boundary:**
   - Currently `x_0`, `q_t`, `A_{ij}`, `f^{-1}`, `\mathbb{R}^n` are mined as
     compound symbols linked to `base_symbol`, while `x^2` decomposes into `x`.
   - Should subscripted expressions like `x_{t+1}` or `P(x_t \mid x_{t-1})`
     always link to `x_t` / `x` without exploding the canonical symbol table on
     every distinct index expression (`x_1`, `x_2`, ..., `x_n`, `x_{t+1}`)?
     *Hypothesis:* A family-collapse rule (canonicalizing `x_i`, `x_j`, `x_k`
     under a template `x_\bullet` when index vars are bound, while keeping
     distinguished constants like `x_0` separate) could cut noise significantly!
3. **Sub-expression `\htmlData` nesting in KaTeX:**
   - Right now `subspan` instruments leaf symbols with `\htmlData{tex-sym=...}`
     and wraps the whole equation outside KaTeX (`data-tex-expr`).
   - Should we also support nested `\htmlData{tex-span=...}` for intermediate
     sub-expressions (LHS/RHS, fractions, big-op bodies) inside KaTeX, and test
     actual KaTeX rendering in Node.js (`katex.renderToString`) in CI to verify
     zero spacing/parse regressions?
4. **HTML & SSG integration (post-render DOM binding vs. source rewriting):**
   - For Markdown static site generators that sanitize raw HTML, is a pure
     sidecar + post-render KaTeX DOM matcher (matching rendered `.katex`
     `<annotation encoding="application/x-tex">` hashes at runtime!) a cleaner
     default than rewriting Markdown with `<span class="tex-ann">`?
5. **Adversarial verification pass in the skills:**
   - Should both skills include an optional isolated "reviewer/critic" pass
     (e.g. checking generated glosses against source prose without seeing the
     drafter's reasoning) before rendering?
6. **Multi-file / cross-post notation graphs:**
   - Should `mine` accept a directory/glob of related posts/chapters so a symbol
     defined in Part 1 can link across files in Part 2?
