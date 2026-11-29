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

Install with `pip install tex-mining` and run `texmine` (activate the virtualenv if you used
one), as in `tex-gloss`. In a checkout, `PYTHONPATH=src python3 -m texmine <command>` also works.

## Workflow

### Step 1 — Deterministic Scan & Anchor Mining (Zero LLM Tokens)

```bash
texmine scan <document>
texmine anchors <document>        # optional: prints the ranked candidates (-o FILE saves them, relative to the CWD)
```

`plan --stages 3` mines the same anchors itself, so this step is only for looking at them.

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
   `multi-section-definitions` or `font-collision`. These flags are heuristic: an overload the
   author announces in words ("let $\pi$ also denote …") can go unflagged and so never become a
   candidate. If you know of one, mention it in the triage result rather than invent an anchor.
6. **Inferential pivots** (`inferential-pivot`): Theorem/Lemma/Definition/Hence
   transitions paired with math.

### Step 2: triage (one job, one worker)

```bash
texmine plan <document> --stages 3            # writes jobs/T001.json (optionally --aside-budget N)
texmine prompt <document> T001                # self-contained prompt: send it as is
# write the JSON reply to .texmine/<stem>/results/T001.json, then:
texmine merge <document>
```

`merge` prints only the glossary summary. To check that a T or D result was accepted, look at
`.texmine/<stem>/merge-report.json`, or render and look.

The triage worker sees all ranked candidates at once, because deciding what is redundant
(with the author's prose, or with another aside) needs the whole set. It picks at most the
budget (~1 aside per 350 words, at least 2 blocks apart), giving each a `kind`, a
`placement` (`margin` / `inline` / `details`) and a one-sentence `focus`. Read
`references/aside-taxonomy.md` and `references/density-and-style.md` if you are the worker.
Choosing *fewer* is a valid answer.

### Step 3: isolated drafting (one fresh worker per aside)

```bash
texmine plan <document> --stages 4            # D001…: one job per triaged anchor
texmine prompt <document> D001                # → results/D001.json, and so on
texmine merge <document>
```

**Each D job must go to a fresh context** (a new subagent, worker or conversation). The
prompt holds only that paragraph, the one before it, the symbol glosses from `tex-gloss`
(if it ran), and the triage `focus`. That isolation is what keeps asides from converging on
the same phrasing. `merge` checks that `anchor_text` occurs exactly once in the
paragraph's prose (outside math), as well as the lengths, kind and inline TeX. Hand
errors back to the worker that produced them.

Automated alternative: `texmine run <document> --exec '<llm cli>' --stage 3`, then merge,
`plan --stages 4`, `run --stage 4`, and merge again.

### Step 4: render (insertion-only)

```bash
texmine render <document> --display tooltip,asides                 # per-aside placement
texmine render <document> --display asides --aside-style markdown-admonition
texmine verify <document>                  # round-trip + KaTeX (needs `texmine setup-js` once)
```

| `--aside-style` | Output | Best for |
|-------|--------|----------|
| `auto` (default) | margin notes float level with their paragraph on wide screens; `inline` / `details` below it. `$…$` pre-rendered when Node is available. The quoted `anchor_text` is underlined and linked on hover | HTML blogs with KaTeX |
| `tufte-html` | Right-margin `.tm-side` + mobile toggle | Wide-margin essays |
| `aside-block` | Collapsible `<details class="tm-aside">` or `<aside>` | Single-column pages |
| `markdown-admonition` | `> [!NOTE]` (formal-unpack, recall, historical) / `> [!TIP]` (intuition) / `> [!IMPORTANT]` (bridge) / `> [!WARNING]` (caveat) | GitHub Markdown, Obsidian, MkDocs |

The admonitions themselves are portable, but `render` still wraps symbols in `\htmlData` and
appends its script and styles, which GitHub's math renderer does not accept. For plain GitHub
Markdown, use the hand-written path below (`texmine marginalia`), which inserts only the asides.

Every insertion is fenced with HTML comments, so `texmine strip <file>` recovers the
original byte for byte.

### Alternative: hand-written asides

If asides come from elsewhere (an editor, a previous run), put them in a JSON list of
`{id, block, type, title, body, placement}` and run
`texmine marginalia <document> asides.json --style tufte-html -o out.md`. This path has no
validation, so check anchors yourself.

## References

- `references/aside-taxonomy.md` — Choosing aside types (`intuition`, `formal-unpack`, `recall`, `bridge`, `historical`, `caveat`)
- `references/density-and-style.md` — Density budgets, voice preservation, and non-patronizing editorial tone
