# Design: mining intent annotations for mathematical writing

> Status: living document. Disagree with it in a PR and change it. Sections marked
> **[open]** are unresolved and especially welcome adversarial input.

## 0. The problem

A reader of mathematical prose has to keep a *symbol table* in their head: what `n` is,
whether `E` is an edge set or an expectation, what `p^{(t)}_{ij}`
indexes. Good writers help with "where …" clauses and nomenclature tables, but these are
local; the reader who jumps into §4 has lost the thread from §2.

We want every TeX fragment (symbol, sub-expression, equation) to be *explorable*: hover
or focus it and see (a) what it is, (b) its **intent**, meaning the role it plays in the
argument as a whole, and (c) where it was introduced and how often it recurs. A second
skill adds prose-level marginalia (background, intuition, history) that stays aligned to
the same catalogue.

## 1. Lineage: what we take from MutaGReP (and what we don't)

MutaGReP (Khan et al. 2025, arXiv:2502.15872) mines a code repository into a symbol
index in two strictly separated phases:

| MutaGReP | here |
|---|---|
| `ast.NodeVisitor` extracts functions/classes/methods with qualified names, docstrings, source, locations (**deterministic**) | `texparse` + `symbols` extract identifier *families*, *variants*, occurrences, sub-expressions, equations with section paths and offsets (**deterministic**) |
| call-graph degree, usage counts, "rankable symbols" (**deterministic**) | occurrence counts, first use, sections spanned, co-occurrence, definition-sentence mining, ambiguity score (**deterministic**) |
| LLM writes *synthetic intents* per symbol: repo name + qualified name + symbol type + code (truncated) | LLM writes `gloss` + `intent` per family/equation: doc card + KWIC contexts + mined definition sentences (budgeted) |
| `instructor` structured output, idempotent JSONL cache, retries | JSON-schema'd results files, content-hash caching, deterministic validation with machine-readable errors |
| embed intents → vector DB | **out of scope**: we stop at annotation and render it |

Key transferable lessons:

1. **Never ask the model what the parser already knows.** Qualified names, locations,
   counts, and standard notation (`\in`, `\mathbb{R}`, `\sum`) are deterministic.
   (`builtin.py` resolves ~250 commands with zero inference.)
2. **The model's job is the part that requires reading**: what *this* author means by
   `u`, and why it matters.
3. **Isolation per symbol with homogeneous context** gives homogeneous descriptions, which
   is what made MutaGReP's intents comparable across a repo. We keep that homogeneity
   (fixed fields, length limits) but relax strict isolation where neighbouring symbols
   inform each other (see §4).
4. **Idempotence**: rerunning after a small edit must only re-annotate what changed.

Where we differ: code symbols have unique qualified names, but math symbols are
*overloaded* by design (`n` is "number of states" in §2 and "step index" in §4). So our unit is a *family* with one or more *senses*, each with a scope.

## 2. Data model

```
Document
 ├─ sections (heading path, like a qualified-name prefix: "3. The Firing Squad theorem")
 ├─ paragraphs → sentences (math spans replaced by ⟦s12⟧ placeholders for KWIC)
 └─ spans s1..sN   (inline/display; delimiter; raw TeX; offsets; section; paragraph)
       └─ parse tree (offset-preserving; texparse.Node)
            ├─ occurrences o1..oM   (identifier nodes, incl. their scripts)
            │     family  = base identity: x, \alpha, \mathrm{S}, \hat{x}, \mathcal{A}
            │     variant = family + identity-bearing scripts: \mathrm{S}_{1}, p_{ij}^{(t)}
            │     script roles: sub=index; sup ∈ {power, inverse, transpose, marker, index}
            ├─ operators (rel/bin/op/arrow…; builtin glosses)
            └─ sub-expression candidates x1..xK (\frac, \sqrt, f(x) applications,
                  tuples (a,b), \left…\right groups, sets \{…\})
Catalog
 ├─ families f1..fF: key, category, variants, occurrences, first use, sections, count,
 │     co-occurring families, definition candidates (scored sentences), builtin gloss,
 │     ambiguity score, content hash
 └─ prose mentions: bare letters in prose that match roman-font math symbols ("graph G")
Glossary (merged LLM output + builtins)
 ├─ families: senses[{gloss, intent, scope, template, defined_at}], variant overrides
 ├─ equations: gloss, intent, sub-expression glosses
 └─ provenance: job id, model/agent name (self-reported), hash
```

### 2.1 Templates: one call per family, instantiated per occurrence

The LLM may return a slot template for a family, e.g. for `p` in a Markov-chain text:

```
"probability of moving from state {sub.0} to state {sub.1} in {sup} steps"
```

The renderer fills slots per occurrence deterministically: `p^{(t+1)}_{i,j}` becomes
"probability of moving from state $i$ to state $j$ in $(t+1)$ steps". This is the main token saving over
per-occurrence annotation, and it also keeps occurrence glosses consistent.

Slots: `{sub}`, `{sup}`, `{sub.N}`/`{sup.N}` (comma-split), `{arg}` (function argument in
`f(x)` applications), `{base}`.

## 3. Pipeline

```
scan  ─► catalog.json ─► plan ─► jobs/*.json ─► (agents) ─► results/*.json ─► merge ─► glossary.json
                                   ▲    prompt <job> renders a self-contained prompt   │
                                   └──── run --exec "<cli>" (optional automation) ─────┘
glossary.json ─► render (source | postrender) ─► annotated doc + texmine.{css,js} ─► verify
             └─► lint (notation hygiene report; zero inference)
```

All state lives in `.texmine/<doc-stem>/` next to the document, so it is inspectable,
diffable, and resumable by a different agent than the one that started.

## 4. Batching vs isolation

The policy is deterministic (in `plan.py`), so different agents produce the same job set:

| Unit | Policy | Why |
|---|---|---|
| Doc card (title, outline, intro) | deterministic, no LLM | shared prompt prefix, which helps provider-side prompt caching |
| Builtin-only families | no job | zero tokens |
| Ordinary families | **batched** by section of first use, ≤ `batch_size` families and ≤ `budget` chars | neighbours defined together inform each other (`G = (V, E)`); amortises the doc card |
| High-ambiguity families (multi-section definitions, font collisions like `E` vs `\mathrm{E}`, many variants) | **isolated**: one family per job, more context | cross-contamination is the failure mode; a solo job gets the full KWIC budget |
| Equations / sub-expressions | **stage 2**, batched per section, *after* family glosses are merged | equation glosses should cite symbol glosses, not re-derive them |
| Prose asides (marginalia skill) | per section, isolated from other sections | asides must be grounded locally; global context comes via the glossary |

An orchestrating agent maps jobs onto its own concurrency model: Claude subagents,
Gemini/Antigravity parallel agents, Codex tasks, or plain sequential calls. **Isolated
jobs should go to fresh contexts**; batched jobs may share one.

**[open]** Is "section of first use" the right batching key, or should we cluster by
co-occurrence graph communities (cheap with a union-find over spans)?

## 5. Rendering

Rewriting happens at the *source* level by insertion only:

- occurrence: `x_i^2` → `\htmlData{tm-o=o17}{x_i^2}` (wraps the whole scripts node, so
  sub/sup stacking is unchanged)
- equation: an *empty* leading marker `\htmlData{tm-e=s4}{}`. We checked against KaTeX 0.16:
  it is transparent to unary-minus detection, `\tag`, and top-level `\\`.
- sub-expression: `\htmlData{tm-x=x3}{...}` (nested intervals; partial overlap rejected)

KaTeX's `htmlData` node is transparent to atom spacing (wrapping `=` keeps `mrel`
spacing), so even relations can be wrapped. The one observable difference is where
inline math may line-break (KaTeX splits "bases" after relations; a wrapper fuses them).
`verify` renders original and annotated TeX and compares them.

Integration modes:

1. **source**: the site's KaTeX must allow `\htmlData`
   (`trust: c => c.command === '\\htmlData'`, `strict: 'ignore'`).
2. **postrender**: for sites that pre-render KaTeX at build time with options you can't
   change: read each `.katex` element's `<annotation encoding="application/x-tex">`,
   look up the annotated TeX, re-render with Node KaTeX, and swap in.
3. **MathJax**: `\data{tm-o=o17}{...}` via the `html` extension (**[open]** untested).

Display modes (combinable): `tooltip` (hover/focus/tap; breadcrumb of nesting:
symbol ⊂ sub-expression ⊂ equation), `margin` (equation glosses as sidenotes, collapsing
inline on narrow screens), `legend` ("where $x$ is …" under display equations),
`nomenclature` (appendix table with first-use back-links).

## 6. Things deliberately *not* done by the LLM

- deciding what is a symbol, or its identity key
- counting, locating, first-use, cross-references
- standard notation
- choosing batch boundaries
- instantiating templates per occurrence
- validating output shape, TeX balance, anchor existence
- notation lint (font collisions, `E_o` vs `E_0` confusables, used-before-defined)
