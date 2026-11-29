// Visual parity: render original and annotated TeX side by side in Chromium and compare pixels.
// stdin: [{id, a, b, display}] → stdout: [{id, same, a: [w,h], b: [w,h], diff}]
import { createRequire } from "module";
import katex from "katex";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const input = JSON.parse(await new Promise((res) => { let s = ""; process.stdin.on("data", (d) => (s += d)); process.stdin.on("end", () => res(s)); }));
const css = require("fs").readFileSync(require.resolve("katex/dist/katex.min.css"), "utf8")
  .replace(/url\(fonts\//g, "url(file://" + require("path").dirname(require.resolve("katex/dist/katex.min.css")) + "/fonts/");
const opts = { trust: (c) => c.command === "\\htmlData", strict: "ignore", throwOnError: false };
const cells = input.map(({ id, a, b, display }) => {
  const r = (t) => katex.renderToString(t, { ...opts, displayMode: !!display });
  return `<div class="pair"><div class="m" id="a-${id}">${r(a)}</div><div class="m" id="b-${id}">${r(b)}</div></div>`;
}).join("");
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1 });
await page.setContent(`<html><head><style>${css} body{margin:0;background:#fff;font-size:20px} .m{display:inline-block;padding:4px} .pair{margin:6px}</style></head><body>${cells}</body></html>`, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
const out = [];
for (const { id } of input) {
  const ea = await page.$(`#a-${id}`), eb = await page.$(`#b-${id}`);
  const [ba, bb] = [await ea.boundingBox(), await eb.boundingBox()];
  const [pa, pb] = [await ea.screenshot(), await eb.screenshot()];
  const same = Buffer.compare(pa, pb) === 0;
  let diff = null;
  if (!same) {
    diff = await page.evaluate(async ([x, y]) => {
      const load = (b64) => new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.src = "data:image/png;base64," + b64; });
      const [ia, ib] = await Promise.all([load(x), load(y)]);
      if (ia.width !== ib.width || ia.height !== ib.height) return { size: true, frac: 1 };
      const c = document.createElement("canvas"); c.width = ia.width; c.height = ia.height;
      const g = c.getContext("2d");
      g.drawImage(ia, 0, 0); const da = g.getImageData(0, 0, c.width, c.height).data;
      g.clearRect(0, 0, c.width, c.height); g.drawImage(ib, 0, 0); const db = g.getImageData(0, 0, c.width, c.height).data;
      let n = 0; for (let k = 0; k < da.length; k += 4) if (Math.abs(da[k] - db[k]) + Math.abs(da[k + 1] - db[k + 1]) + Math.abs(da[k + 2] - db[k + 2]) > 24) n++;
      return { size: false, frac: n / (c.width * c.height) };
    }, [pa.toString("base64"), pb.toString("base64")]);
  }
  out.push({ id, same: same || (diff && !diff.size && diff.frac === 0), a: [ba.width, ba.height], b: [bb.width, bb.height], diff });
}
await browser.close();
process.stdout.write(JSON.stringify(out));
