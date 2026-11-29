// Visual parity: does annotated TeX render pixel-identically to the original?
// stdin: [{id, a, b, display}] → stdout: [{id, same, a: [w,h], b: [w,h], diff}]
//
// Both renders go into the *same* absolutely positioned stage at integer coordinates, one
// after the other, and are captured with the same integer clip. (Rendering them side by side
// makes sub-pixel x offsets differ, which changes anti-aliasing and gives false diffs.)
import { createRequire } from "module";
import fs from "fs";
import path from "path";
const require = createRequire(process.env.TEXMINE_JS_BASE ? process.env.TEXMINE_JS_BASE.replace(/\/?$/, "/") : import.meta.url);
const katex = require("katex");
let chromium;
try { ({ chromium } = require("playwright")); } catch { ({ chromium } = createRequire(import.meta.url)("playwright")); }
const input = JSON.parse(await new Promise((res) => { let s = ""; process.stdin.on("data", (d) => (s += d)); process.stdin.on("end", () => res(s)); }));
const cssPath = require.resolve("katex/dist/katex.min.css");
const css = fs.readFileSync(cssPath, "utf8").replace(/url\(fonts\//g, "url(file://" + path.dirname(cssPath) + "/fonts/");
const opts = { trust: (c) => c.command === "\\htmlData", strict: "ignore", throwOnError: false };
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1, viewport: { width: 1400, height: 900 } });
await page.setContent(`<html><head><style>${css} body{margin:0;background:#fff;font-size:20px}
  #stage{position:absolute;left:16px;top:16px;white-space:nowrap}</style></head><body><div id="stage"></div></body></html>`);
// warm the fonts
await page.evaluate((h) => { document.getElementById("stage").innerHTML = h; }, katex.renderToString("x\\sum\\mathcal{A}\\mathbb{R}\\mathrm{S}", opts));
await page.evaluate(() => document.fonts.ready);

async function shot(html) {
  await page.evaluate((h) => { document.getElementById("stage").innerHTML = h; }, html);
  const box = await page.evaluate(() => { const r = document.getElementById("stage").getBoundingClientRect(); return [r.width, r.height]; });
  const clip = { x: 0, y: 0, width: Math.ceil(box[0]) + 32, height: Math.ceil(box[1]) + 32 };
  return { box, png: await page.screenshot({ clip }) };
}

const out = [];
for (const { id, a, b, display } of input) {
  const r = (t) => katex.renderToString(t, { ...opts, displayMode: !!display });
  const A = await shot(r(a)), B = await shot(r(b));
  const same = Buffer.compare(A.png, B.png) === 0;
  let diff = null;
  if (!same) {
    diff = await page.evaluate(async ([x, y]) => {
      const load = (b64) => new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.src = "data:image/png;base64," + b64; });
      const [ia, ib] = await Promise.all([load(x), load(y)]);
      const w = Math.max(ia.width, ib.width), h = Math.max(ia.height, ib.height);
      const c = document.createElement("canvas"); c.width = w; c.height = h;
      const g = c.getContext("2d");
      g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); g.drawImage(ia, 0, 0); const da = g.getImageData(0, 0, w, h).data;
      g.fillRect(0, 0, w, h); g.drawImage(ib, 0, 0); const db = g.getImageData(0, 0, w, h).data;
      let n = 0;
      for (let k = 0; k < da.length; k += 4) if (Math.abs(da[k] - db[k]) + Math.abs(da[k + 1] - db[k + 1]) + Math.abs(da[k + 2] - db[k + 2]) > 24) n++;
      return { size: ia.width !== ib.width || ia.height !== ib.height, pixels: n, frac: n / (w * h) };
    }, [A.png.toString("base64"), B.png.toString("base64")]);
  }
  out.push({ id, same: same || (diff && diff.pixels === 0), a: A.box, b: B.box, diff });
}
await browser.close();
process.stdout.write(JSON.stringify(out));
