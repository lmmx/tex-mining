// Render a batch of TeX strings with KaTeX. stdin: [{id, tex, display}] → stdout: [{id, ok, error, html}]
// trust is limited to \htmlData, as texmine's docs tell sites to configure it.
import katex from "katex";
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
