# Integrating with a site

## A. Client-side KaTeX (auto-render)

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.22/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.22/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.22/dist/contrib/auto-render.min.js"
  onload="renderMathInElement(document.body, {
    delimiters: [{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],
    trust: (c) => c.command === '\\htmlData', strict: 'ignore'
  }); document.dispatchEvent(new Event('texmine:rendered'))"></script>
```

`texmine.js` must run **after** KaTeX has rendered. With inline assets (the default) it
is appended at the end of the document. If math renders later than that, load
`texmine.js` from the render callback instead (`--assets link`).

## B. Build-time KaTeX (static site generators)

Pass the same `trust`/`strict` options to the generator's KaTeX call (markdown-it-katex,
remark-math + rehype-katex, pandoc's `--katex` (client-side), etc.). If the generator
doesn't expose KaTeX options, there are two routes:

1. **postrender**: run texmine on the *built* HTML (`texmine scan/plan/…/render site/post.html`). It
   finds each rendered `.katex` element by its `<annotation encoding="application/x-tex">`,
   re-renders the annotated TeX with Node KaTeX, and swaps it in.
   Rendered KaTeX keeps its source in `<annotation encoding="application/x-tex">`, so no
   source file is needed. Pin `js/package.json`'s KaTeX to the site's minor version so the
   swapped elements match the site's KaTeX CSS. Tooltip TeX is pre-rendered at build time,
   so the page doesn't need KaTeX's JS.

## C. MathJax 3

`--backend mathjax` writes `\data{tm-o=…}{…}` (MathJax `html` extension; load
`[tex]/html` and add `'html'` to `packages`). The JS currently looks for KaTeX containers;
MathJax support is **untested** (`docs/ideas.md`).

## Markdown caveats

- Some Markdown renderers process `_` and `*` inside `$…$` when they aren't math-aware.
  texmine inserts only `\htmlData{…}{` and `}`, so it adds no new `_`/`*`, but it can't fix
  a renderer that already mangles your math.
- The appended `<script type="application/json">` block needs raw HTML pass-through.
  If that is disabled, use `--assets link` and serve the payload yourself (planned:
  `--data file`).
