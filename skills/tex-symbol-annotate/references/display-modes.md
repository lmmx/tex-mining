# Display Modes & UX Tradeoffs

Different publishing pipelines (Hugo, Zola, Astro, MkDocs, Jekyll, Eleventy,
GitHub Markdown, raw HTML) have different constraints on HTML embedding, JS
assets, and KaTeX configuration. Pick the lightest mode that fits the target.

## 1. `sidecar` (Non-Invasive JSON Manifest)

- **Modifies source prose?** No.
- **Requires KaTeX `trust: true`?** No.
- **Best for:** Sites that build their own UI component, notation drawer, or
  glossary panel from structured JSON.

## 2. `tooltip` (`?` Trigger Badge + Popover — Recommended Default)

- **Modifies source prose?** Wraps math spans in `.tex-ann` with a small `?`
  `<button>` trigger; **raw TeX inside `$...$` / `$$...$$` is never altered**.
- **Requires KaTeX `trust: true`?** No.
- **Zero-JS degradation:** Every trigger includes a `title` and `aria-label`
  containing `short_gloss`.
- **With `tex-annotations.js`:** Hovering/clicking `?` opens an accessible
  popover showing the equation summary, global role, and interactive symbol
  chips for every symbol in that equation.

## 3. `subspan` (Native KaTeX Per-Symbol + Enclosing-Span Exploration)

- **Modifies source prose?** Instruments atomic symbols inside TeX with
  `\htmlData{tex-sym=<id>}{...}` **plus** the outer equation wrapper.
- **Requires KaTeX `trust: true`?** **Yes** (or a `trust` callback allowing
  `\htmlData`).
- **UX advantage:** Hovering or tapping an individual symbol *inside* a rendered
  equation highlights that symbol, softly highlights every other occurrence of
  that symbol on the page, and shows a breadcrumb (`Equation › Symbol`) to step
  up to the enclosing equation.

## 4. `inline` (Zero-JS Collapsible Notation Keys)

- **Modifies source prose?** Injects `<details class="tex-inline-key">` blocks
  under display equations (fenced with idempotent `<!-- tex-mining:begin -->`
  comments).
- **Requires JS or KaTeX `trust: true`?** No. Works in static HTML, GitHub
  Markdown, email newsletters, and RSS readers.

## Combining With `tex-marginalia`

A strong pattern for dense mathematical essays:
- Use `tooltip` or `subspan` for **fast micro-recall** of individual symbols and
  equation components.
- Use `tex-marginalia` (Skill 2) sparingly for **macro-context**: intuition,
  recall reminders after long gaps, historical/terminological bridges, and
  caveats.
