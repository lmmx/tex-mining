---
name: tex-marginalia
description: >
  Mine readability bottlenecks, long symbol-recall gaps, notation density
  spikes, and conceptual pivots in mathematical/technical writing using
  `texmine`, then draft restrained, grounded marginalia (Tufte-style sidenotes,
  collapsible inline asides, or Markdown callouts). Use when a mathematical
  essay, translation, paper, or technical blog post needs contextual commentary
  without cluttering the primary text.
---

# Grounded Contextual Marginalia & Inline Block Asides

Add high-signal contextual commentary (intuition, recall reminders, formal
unpacking, conceptual bridges, historical notes, or notation caveats) anchored
to **deterministically mined readability bottlenecks** — rather than guessing
where to drop notes or flooding every paragraph with commentary.

Composes cleanly with `tex-gloss`: if `.texmine/<doc>/glossary.json` already
exists, reuse its symbol glosses so marginalia terminology stays 100% consistent
with interactive symbol tooltips.

## Running the CLI

Prefer `texmine` if installed, or run from the repo checkout with zero external
dependencies:

```bash
PYTHONPATH=src python3 -m texmine <command> ...
```

## Workflow

### Step 1 — Deterministic Scan & Anchor Mining (Zero LLM Tokens)

```bash
texmine scan <document>
texmine anchors <document> -o .texmine/anchors.json
```

`texmine anchors` deterministically ranks blocks using six friction signals:
1. **Long symbol-recall gaps** (`long-recall-gap`): a non-builtin symbol
   reappears after many intervening blocks without reminders.
2. **Novel-symbol bursts** (`novel-symbol-burst`): 3+ new free symbols
   introduced in a single block.
3. **High equation complexity** (`high-equation-complexity`): display spans
   with many distinct symbols or nested sub-expressions.
4. **Notation density spikes** (`notation-density-spike`): high symbol-to-word
   ratio in a prose block.
5. **Ambiguity boundaries** (`ambiguity-boundary`): symbols flagged
   `multi-section-definitions` or `font-collision`.
6. **Inferential pivots** (`inferential-pivot`): Theorem/Lemma/Definition/Hence
   transitions paired with math.

### Step 2 — Pass 1: Holistic Triage (One Cheap Pass)

Read `references/aside-taxonomy.md` and `references/density-and-style.md`.

Inspect `.texmine/anchors.json`:
- Respect `recommended_budget` (~1 aside per 350 words) and `min_block_spacing`
  (at least 2 blocks apart).
- Keep only anchors where commentary adds non-redundant value (skip paragraphs
  the author already explains clearly in prose).
- Assign each selected anchor an `aside_type` (`intuition`, `formal-unpack`,
  `recall`, `bridge`, `historical`, `caveat`).

### Step 3 — Pass 2: Contextually Isolated Drafting

Spawn an isolated worker / fresh context per selected anchor, passing ONLY:
- The anchor metadata & triggering signals from `.texmine/anchors.json`
- The local surrounding blocks
- Relevant symbol glosses from `.texmine/<doc>/glossary.json` (if available)

Write the resulting list to `.texmine/asides.json`:

```json
{
  "asides": [
    {
      "id": "a001",
      "block": 14,
      "type": "recall",
      "title": "Recall: transition kernel P",
      "body": "Here P is the stochastic matrix introduced in Section 1 (rows sum to 1), now raised to the k-th power for k-step reachability.",
      "placement": "collapsible"
    }
  ]
}
```

### Step 4 — Insertion-Only Render

Choose the presentation style matching the target publishing pipeline:

| Style | Output | Best for |
|-------|--------|----------|
| `tufte-html` | Right-margin `.tm-side` on desktop + mobile toggle | Wide-margin essays / blogs (pair with `texmine.css`) |
| `aside-block` | Collapsible `<details class="tm-aside">` or `<aside>` | Single-column blogs, docs, HTML pages |
| `markdown-admonition` | Portable `> [!NOTE]` / `> [!TIP]` / `> [!WARNING]` | GitHub Markdown, Obsidian, MkDocs |

```bash
texmine marginalia <document> .texmine/asides.json \
  --style tufte-html \
  -o out/with-marginalia.md
```

Every injection is fenced with `<!-- texmine:aside:begin ... -->` /
`<!-- texmine:aside:end -->`; `texmine strip <file>` recovers the original text
byte for byte.

## References

- `references/aside-taxonomy.md` — Choosing aside types (`intuition`, `formal-unpack`, `recall`, `bridge`, `historical`, `caveat`)
- `references/density-and-style.md` — Density budgets, voice preservation, and non-patronizing editorial tone
