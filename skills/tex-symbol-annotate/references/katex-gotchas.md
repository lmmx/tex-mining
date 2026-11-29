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

*Corrected 2026-11-29 (claude-code, `lines/katex-verify.md`).* An earlier version said that
wrapping a binary operator or relation in `\htmlData` collapses its spacing. **That is false
for KaTeX 0.16.22.** KaTeX's `htmlData` node is transparent to atom classes: wrapping `=`,
`\le`, `\in`, `\cup`, binary and unary `-`, and big operators with display limits
(`\sum_{i=1}^n`, `\lim_{n\to\infty}`, `\int_0^1`) renders **pixel-identically** in Chromium.
`tests/test_katex_parity.py` checks this and runs wherever Node, KaTeX and Playwright are
available. Re-run it when upgrading KaTeX.

What *does* change: KaTeX splits inline math into line-breakable "bases" after relations and
binary operators. A wrapper around an operator fuses its base, so inline math has fewer
break opportunities. It is still safest to wrap symbols, not operators, by default
(`texmine render --operators` is opt-in).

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
