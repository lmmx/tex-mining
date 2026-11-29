# KaTeX Gotchas & Safety Guidelines

## 1. `trust: true` and `\htmlData`

KaTeX disables HTML extension macros (`\htmlData`, `\htmlClass`, `\htmlId`,
`\htmlStyle`) by default. Before using `--mode subspan`, verify the target
renderer enables `\htmlData`:

```js
katex.render(tex, el, {
  trust: (context) => context.command === "\\htmlData",
  strict: (errorCode) => (errorCode === "htmlExtension" ? "ignore" : "warn"),
});
```

Allowlisting *only* `\\htmlData` is safer than blanket `trust: true` on sites
that render untrusted content. If you cannot modify the KaTeX configuration,
use `--mode tooltip` or `--mode inline`.

## 2. Preserving TeX Math Spacing

In KaTeX, `\htmlData` wraps its argument in an ordinary math atom (`mord`).
Wrapping a binary operator (`+`, `-`, `\otimes`) or relation (`=`, `\in`, `\to`)
directly in `\htmlData` collapses TeX's surrounding spacing!

`tex_mining`'s `instrument_tex_subspans` avoids this deterministically by
wrapping **only atomic/compound symbol nodes** — never bare operators,
relations, or `\left`/`\right` delimiters.

## 3. Nested Hover & Touch Accessibility

Pure CSS `:hover` tooltips fail on touchscreens and keyboard navigation, and
nested spans cause flickering tooltips when hovering an inner symbol inside an
outer equation span.

The bundled `tex-annotations.js` solves both:
- Uses real `<button>` triggers for keyboard focus (`Tab` / `Enter` / `Escape`).
- Clicking/tapping pins the popover for touch users; tapping outside dismisses.
- Uses a `Equation › Symbol` breadcrumb instead of stacking two overlapping
  popovers simultaneously.

## 4. Markdown Parser Interactions

Some Markdown parsers (e.g., CommonMark / Goldmark without raw HTML pass-through)
escape raw `<div>` / `<span>` blocks or refuse to parse Markdown inside HTML
blocks unless blank lines surround `$$...$$`. Test one equation in the target
static site generator before bulk-rendering, or prefer `--mode sidecar` +
post-render DOM binding when raw HTML in Markdown is restricted.
