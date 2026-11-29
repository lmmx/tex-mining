// Keyboard-model accessibility probe (render-texmine): loads a texmine-annotated page in Chromium
// and records what the accessibility tree exposes at each keyboard step. Not a screen reader: it
// reports the roles, names, descriptions and live-region text a screen reader would be given.
//
//   NODE_PATH=$(npm root -g) node js/a11y_probe.cjs page.html [tabs]   → JSON on stdout
"use strict";
const { chromium } = require("playwright");

(async () => {
  const [page, tabsArg] = process.argv.slice(2);
  const tabs = +(tabsArg || 3);
  const browser = await chromium.launch();
  const p = await browser.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(String(e)));
  await p.route(/^https?:/, (r) => r.abort()); // offline: the page must work from its own bytes
  await p.goto("file://" + page);
  const cdp = await p.context().newCDPSession(p);
  async function ax(expr) {
    const { result } = await cdp.send("Runtime.evaluate", { expression: expr });
    if (!result.objectId) return null;
    const { nodes } = await cdp.send("Accessibility.getPartialAXTree", { objectId: result.objectId, fetchRelatives: false });
    const n = nodes[0], v = (k) => (n[k] && n[k].value) || "";
    const props = {};
    (n.properties || []).forEach((q) => { props[q.name] = q.value.value; });
    return { role: v("role"), name: v("name"), description: v("description"), ignored: !!n.ignored, props };
  }
  const state = () => p.evaluate(() => {
    const t = document.querySelector(".tm-tip"), live = document.querySelector('[role="status"]');
    const a = document.activeElement;
    return {
      tipHidden: !t || t.hidden, tipText: t ? t.textContent.replace(/\s+/g, " ").trim() : "",
      tipInFocused: !!(t && !t.hidden && document.querySelector(".tm-active") && a.contains(document.querySelector(".tm-active"))),
      live: live ? live.textContent : null, describedby: a.getAttribute("aria-describedby"),
    };
  });
  const focusables = await p.evaluate(() => [...document.querySelectorAll('[tabindex="0"]')].map((x) => ({
    role: x.getAttribute("role"), label: x.getAttribute("aria-label") || "", glossed: x.hasAttribute("data-tm-eq"),
  })));
  const stops = [];
  for (let i = 0; i < tabs; i++) {
    await p.keyboard.press("Tab");
    const stop = { focused: await ax("document.activeElement"), state: await state(), keys: [] };
    for (const k of ["ArrowRight", "ArrowRight", "ArrowUp", "ArrowDown"]) {
      await p.keyboard.press(k);
      stop.keys.push({ key: k, state: await state() });
    }
    stops.push(stop);
  }
  await p.keyboard.press("Escape");
  const tip = await ax('document.querySelector(".tm-tip")');
  const status = await ax('document.querySelector(\'[role="status"]\')');
  console.log(JSON.stringify({ errors, focusables, stops, tip, status, afterEscape: await state() }));
  await browser.close();
})().catch((e) => { console.error(String(e)); process.exit(2); });
