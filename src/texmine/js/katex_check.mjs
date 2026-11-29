// Render a batch of TeX strings with KaTeX. stdin: [{id, tex, display}] → stdout: [{id, ok, error, html}]
// trust is limited to \htmlData, as texmine's docs tell sites to configure it.
import { createRequire } from "module";
// resolve katex from the directory texmine found it in (TEXMINE_JS_BASE), not from this file's location
const require = createRequire(process.env.TEXMINE_JS_BASE ? process.env.TEXMINE_JS_BASE.replace(/\/?$/, "/") : import.meta.url);
const katex = require("katex");
const input = JSON.parse(await new Promise((res) => { let s = ""; process.stdin.on("data", (d) => (s += d)); process.stdin.on("end", () => res(s)); }));
const opts = { trust: (c) => c.command === "\\htmlData", strict: "ignore", throwOnError: true };
const out = input.map(({ id, tex, display }) => {
  try {
    return { id, ok: true, html: katex.renderToString(tex, { ...opts, displayMode: !!display }) };
  } catch (e) {
    return { id, ok: false, error: String(e.message || e) };
  }
});
process.stdout.write(JSON.stringify(out));
