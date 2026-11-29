---
name: tex-marginalia
description: >
  Mine readability bottlenecks, long symbol-recall gaps, notation density
  spikes, and conceptual pivots in mathematical/technical writing, then draft
  restrained, grounded marginalia (Tufte-style sidenotes, collapsible inline
  asides, or Markdown callouts). Use when a mathematical essay, translation,
  paper, or technical blog post needs contextual commentary without cluttering
  the primary text.
---

# Grounded Contextual Marginalia & Inline Block Asides

Add high-signal contextual commentary (intuition, recall reminders, formal
unpacking, conceptual bridges, historical notes, or notation caveats) anchored
to **deterministically mined readability bottlenecks** — rather than guessing
where to drop notes or flooding every paragraph with commentary.

Composes cleanly with `tex-symbol-annotate`: if `.tex-mining/annotations.jsonl`
already contains Pass 1 symbol glosses, this skill automatically reuses them to
keep marginalia terminology 100% consistent with symbol tooltips.

## Running the CLI

Prefer `tex-mining` if installed, or run from the repo checkout with zero
external dependencies:

```bash
PYTHONPATH=src python3 -m tex_mining <command> ...
```

## Workflow

### Step 1 — Mine Document & Readability Anchors (Zero LLM Tokens)

```bash
# Skip if catalog.json already exists from tex-symbol-annotate
tex-mining mine <document> -o .tex-mining/catalog.json

# Mine deterministic anchor candidates + compute density budget
tex-mining plan .tex-mining/catalog.json \
  --mode marginalia \
  -a .tex-mining/annotations.jsonl \
  -o .tex-mining/marginalia-plan.json
```

The anchor miner deterministically ranks paragraphs and equations using six
readability signals:
1. **Long symbol-recall gaps**: a symbol defined/last used many paragraphs ago
   reappears without intervening reminders.
2. **Novel-symbol bursts**: 3+ new free symbols introduced in one block.
3. **High equation complexity**: deep or multi-line display equations.
4. **Notation density spikes**: high symbol-to-prose ratio.
5. **Overloading boundaries**: potential scope shifts on a reused glyph.
6. **Structural/inferential pivots**: Theorem/Definition/Lemma or dense
   "therefore / hence / equivalently" transitions paired with math.

### Step 2 — Pass 1: Holistic Triage (One Cheap Pass)

Read `references/aside-taxonomy.md` and `references/density-and-style.md`.

Inspect `triage_packet` in `.tex-mining/marginalia-plan.json`:
- Respect `recommended_budget` (default ~1 aside per 350 words) and
  `min_para_spacing` (at least 2 paragraphs apart) so marginalia stays crisp
  and breathable.
- Select only anchor candidates where an aside adds **non-redundant** value
  (skip paragraphs the author already explained clearly in prose!).
- Assign each chosen anchor an `aside_type` (`intuition`, `formal-unpack`,
  `recall`, `bridge`, `historical`, `caveat`) and placement (`margin`,
  `collapsible`, or `inline`).

### Step 3 — Pass 2: Contextually Isolated Drafting

Draft each selected aside **in isolation** (1 `draft_packet` per turn or
parallel subagent), seeded ONLY with:
- Its anchor metadata & triggering signals
- Its local paragraph window
- Relevant symbol glosses from `.tex-mining/annotations.jsonl`

Why isolate? Drafting 10 asides in one prompt produces repetitive phrasing
("Notice that here too...") and bloated commentary. Isolation keeps every note
tight, concrete, and faithful to the primary text's voice.

Append each aside to `.tex-mining/annotations.jsonl`:

```json
{
  "kind": "aside",
  "aside_id": "aside_001",
  "anchor_id": "anc_p_0014",
  "para_id": "p_0014",
  "aside_type": "recall",
  "title": "Recall: transition kernel P",
  "body": "Here P is the stochastic matrix introduced in Section 1 (rows sum to 1), now raised to the k-th power to track k-step reachability.",
  "placement": "collapsible",
  "referenced_symbols": ["sym_P_8a12"],
  "content_hash": "<copy content_hash from draft_packet>"
}
```

### Step 4 — Deterministic Validation

```bash
tex-mining validate .tex-mining/catalog.json .tex-mining/annotations.jsonl \
  --allow-partial \
  --max-asides <recommended_budget>
```

Verify zero errors (valid `para_id`, valid `referenced_symbols`, balanced TeX
braces and `$` delimiters) and inspect spacing/budget warnings.

### Step 5 — Render in the User's Chosen Marginalia Style

| Style | Output | Best for |
|-------|--------|----------|
| `tufte-html` | Right-margin sidenote on desktop + checkbox toggle on mobile | Essay/blog layouts with wide margins (pair with `tex-annotations.css`) |
| `aside-block` | Collapsible `<details class="tex-aside">` or `<aside>` block | Standard single-column blogs, docs, HTML pages |
| `markdown-admonition` | Portable `> [!NOTE]` / `> [!TIP]` / `> [!WARNING]` callouts | GitHub Markdown, Obsidian, MkDocs, static site generators |

```bash
tex-mining render .tex-mining/catalog.json .tex-mining/annotations.jsonl \
  --mode marginalia \
  --aside-style tufte-html \
  --assets-dir out/assets \
  -o out/with-marginalia.md
```

All injections are fenced with `<!-- tex-mining:begin kind=aside ... -->` so
re-running updates cleanly.

## References

- `references/aside-taxonomy.md` — When to use each aside type (`intuition`, `formal-unpack`, `recall`, `bridge`, `historical`, `caveat`)
- `references/density-and-style.md` — Density budgets, voice preservation, and avoiding patronizing commentary
