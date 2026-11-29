# Node helpers (development checkout)

The helper scripts live in the package (`src/texmine/js/*.mjs`) so an installed `texmine` has them.
`texmine setup-js` installs their one dependency (KaTeX, pinned in `src/texmine/js/package.json`)
into a cache directory. In a checkout, `cd js && npm install` also works: `texmine` looks for
`node_modules/katex` in `$TEXMINE_JS_DIR`, then here, then in the cache.
