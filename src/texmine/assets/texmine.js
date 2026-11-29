/* texmine.js: explorable glosses for KaTeX math (no dependencies).
 *
 * Reads <script type="application/json" id="texmine-data">, then:
 *  - pointer: hover a symbol / sub-expression / equation → tooltip for the innermost target,
 *    with a breadcrumb of enclosing levels (symbol › sub-expression › equation); click pins.
 *  - keyboard: equations are focusable (KaTeX's HTML layer is aria-hidden, so the symbols
 *    themselves must not be). With an equation focused: ←/→ step through its symbols,
 *    ↑ goes out one level, ↓ goes in, Esc closes. Each equation is a named role="group"; the
 *    tooltip is a plain popup (it holds buttons, so it is not role="tooltip") that the focused
 *    equation points to with aria-describedby; arrow-key moves are announced as plain text
 *    through a separate visually hidden role="status" region.
 *  - display modes (payload.display): tooltip, margin (equation glosses as sidenotes),
 *    legend ("where x is …" under display equations), nomenclature (table of symbols).
 * Gloss text may contain $…$; it is rendered with window.katex when present.
 */
(function () {
  "use strict";
  var curScript = document.currentScript;
  var el = document.getElementById("texmine-data");
  if (el) {
    try { init(JSON.parse(el.textContent)); } catch (e) { return; }
  } else if (curScript && curScript.getAttribute("data-texmine-src")) {
    fetch(curScript.getAttribute("data-texmine-src"))
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); })
      .then(init)
      .catch(function () {});
  }
  function init(D) {
  var modes = D.display || ["tooltip"];
  var has = function (m) { return modes.indexOf(m) >= 0; };

  // ---------------------------------------------------------------- text helpers
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
  }
  var H = D.h || {};
  function tex(s, display) {
    if (!display && H[s]) return H[s];
    if (window.katex) {
      try { return window.katex.renderToString(s, { throwOnError: false, displayMode: !!display }); } catch (e) { /* fall through */ }
    }
    return '<code class="tm-tex">' + esc(s) + "</code>";
  }
  function rich(s) { // "$x$ is …" → HTML
    if (!s) return "";
    var parts = String(s).split(/(?<!\\)\$/), out = "";
    for (var i = 0; i < parts.length; i++) out += i % 2 ? tex(parts[i]) : esc(parts[i]);
    return out;
  }

  // ---------------------------------------------------------------- targets
  var SEL = "[data-tm-o],[data-tm-x],.tm-eq,.tm-mention";
  function eqContainer(marker) {
    return marker.closest(".katex-display") || marker.closest(".katex") || marker.parentElement;
  }
  var eqById = {};
  document.querySelectorAll("[data-tm-e]").forEach(function (m) {
    var id = m.getAttribute("data-tm-e"), c = eqContainer(m);
    if (!c || !D.e[id]) return;
    c.classList.add("tm-eq");
    c.setAttribute("data-tm-eq", id);
    c.setAttribute("tabindex", "0");
    c.setAttribute("role", "group");
    c.setAttribute("aria-label", "Equation. " + (D.e[id].g || "").replace(/\$/g, "") + " Use arrow keys to explore its symbols.");
    eqById[id] = c;
  });
  // equations without a gloss still need a keyboard entry point when they contain symbols
  document.querySelectorAll("[data-tm-o]").forEach(function (n) {
    n.classList.add("tm-sym");
    var c = n.closest(".katex-display") || n.closest(".katex");
    if (c && !c.hasAttribute("tabindex")) {
      c.setAttribute("tabindex", "0");
      c.classList.add("tm-eq");
      c.setAttribute("role", "group");
      c.setAttribute("aria-label", (c.classList.contains("katex-display") ? "Equation" : "Expression") +
        ". Use arrow keys to explore its symbols.");
    }
  });
  document.querySelectorAll("[data-tm-x]").forEach(function (n) { n.classList.add("tm-sub"); });

  function levelsOf(node) { // innermost → outermost list of explorable elements
    var out = [], n = node;
    while (n && n !== document.body) {
      if (n.matches && n.matches(SEL)) out.push(n);
      n = n.parentElement;
    }
    return out;
  }
  function describe(n) {
    if (n.hasAttribute("data-tm-o")) {
      var o = D.o[n.getAttribute("data-tm-o")];
      if (!o) return null;
      var f = D.f[o[0]], s = f.s[o[1]] || {};
      return { kind: "symbol", head: tex(o[3]), gloss: o[2], intent: s.i, fam: f, def: s.d, span: o[4] };
    }
    if (n.classList.contains("tm-mention")) {
      var key = n.getAttribute("data-tm-f"), fi = -1;
      for (var i = 0; i < D.f.length; i++) if (D.f[i].k === key) fi = i;
      if (fi < 0) return null;
      var F = D.f[fi], S = F.s[0] || {};
      return { kind: "symbol", head: tex(F.k), gloss: S.g, intent: S.i, fam: F, def: S.d };
    }
    if (n.hasAttribute("data-tm-x")) {
      var g = D.x[n.getAttribute("data-tm-x")];
      return g ? { kind: "sub-expression", head: "", gloss: g } : null;
    }
    var e = D.e[n.getAttribute("data-tm-eq")];
    var kind = n.classList.contains("katex-display") ? "equation" : "expression";
    return e ? { kind: kind, head: "", gloss: e.g, intent: e.i, sec: e.sec } : null;
  }

  // ---------------------------------------------------------------- tooltip
  var tip = document.createElement("div");
  tip.className = "tm-tip";
  tip.id = "tm-tip";
  tip.hidden = true;
  document.body.appendChild(tip);
  var live = document.createElement("div"); // announcements for keyboard moves within an equation
  live.className = "tm-sr";
  live.setAttribute("role", "status");
  document.body.appendChild(live);
  function spoken() { // the tooltip as plain text: no crumbs, no TeX source, no aria-hidden layer
    var c = tip.cloneNode(true);
    c.querySelectorAll('nav, annotation, [aria-hidden="true"], .tm-meta a').forEach(function (x) { x.remove(); });
    return Array.prototype.map.call(c.querySelectorAll(".tm-head > span, p"), function (x) {
      return x.textContent.replace(/\s+/g, " ").trim();
    }).filter(Boolean).join(". ");
  }
  function announce() { live.textContent = ""; live.textContent = spoken(); }
  var current = null, pinned = false, levels = [], li = 0;

  function clearSameFam() {
    document.querySelectorAll(".tm-same-fam").forEach(function (x) { x.classList.remove("tm-same-fam"); });
  }
  function highlightSameFam(famKey) {
    clearSameFam();
    if (!famKey) return;
    document.querySelectorAll("[data-tm-o]").forEach(function (el) {
      var o = D.o[el.getAttribute("data-tm-o")];
      if (o && D.f[o[0]] && D.f[o[0]].k === famKey) el.classList.add("tm-same-fam");
    });
    document.querySelectorAll(".tm-mention").forEach(function (el) {
      if (el.getAttribute("data-tm-f") === famKey) el.classList.add("tm-same-fam");
    });
  }
  function show(node, lvls) {
    levels = (lvls || levelsOf(node)).filter(function (n) { var d = describe(n); return d && (d.gloss || d.intent); });
    if (levels.indexOf(node) < 0) { if (!pinned) hide(); return; }
    li = Math.max(0, levels.indexOf(node));
    var d = describe(node);
    if (!d || (!d.gloss && !d.intent)) { if (!pinned) hide(); return; }
    document.querySelectorAll(".tm-active").forEach(function (x) { x.classList.remove("tm-active"); });
    highlightSameFam(d.fam ? d.fam.k : null);
    node.classList.add("tm-active");
    current = node;
    var h = "";
    if (levels.length > 1) {
      h += '<nav class="tm-crumbs" aria-label="levels">';
      for (var i = levels.length - 1; i >= 0; i--) {
        var dd = describe(levels[i]);
        if (!dd) continue;
        h += '<button type="button" data-lv="' + i + '"' + (i === li ? ' aria-current="true"' : "") + ">" + dd.kind + "</button>";
        if (i > 0) h += '<span aria-hidden="true">›</span>';
      }
      h += "</nav>";
    }
    h += '<div class="tm-head">' + (d.head ? '<span class="tm-sym-tex">' + d.head + "</span>" : "") +
      '<span class="tm-kind">' + d.kind + "</span></div>";
    if (d.gloss) h += '<p class="tm-gloss">' + rich(d.gloss) + "</p>";
    if (d.intent) h += '<p class="tm-intent">' + rich(d.intent) + "</p>";
    if (d.fam) {
      var meta = [];
      if (d.fam.n) meta.push(d.fam.n + (d.fam.n === 1 ? " use" : " uses"));
      if (d.fam.sec && d.fam.sec.length) meta.push(d.fam.sec.filter(Boolean).slice(0, 3).join(", "));
      if (d.fam.c && d.fam.c !== "high") meta.push(d.fam.c + " confidence");
      h += '<p class="tm-meta">' + esc(meta.join(" · "));
      var target = d.def || d.fam.first;
      if (target && target !== d.span) h += ' · <a href="#" data-jump="' + esc(target) + '">' + (d.def ? "definition" : "first use") + " ↗</a>";
      h += "</p>";
    }
    tip.innerHTML = h;
    tip.hidden = false;
    var owner = node.closest(".tm-eq,.tm-mention"), prev = document.querySelector('[aria-describedby="tm-tip"]');
    if (prev && prev !== owner) prev.removeAttribute("aria-describedby");
    // an equation's own gloss is already its accessible name; describe only what differs from it
    if (owner && !(node === owner && owner.hasAttribute("data-tm-eq"))) owner.setAttribute("aria-describedby", "tm-tip");
    else if (owner) owner.removeAttribute("aria-describedby");
    place(node);
  }
  function place(node) {
    var r = node.getBoundingClientRect(), t = tip.getBoundingClientRect();
    var x = r.left + window.scrollX + r.width / 2 - t.width / 2;
    x = Math.max(window.scrollX + 8, Math.min(x, window.scrollX + document.documentElement.clientWidth - t.width - 8));
    var y = r.bottom + window.scrollY + 8;
    if (r.bottom + t.height + 16 > window.innerHeight && r.top > t.height + 16) y = r.top + window.scrollY - t.height - 8;
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }
  function hide() {
    tip.hidden = true;
    var owner = document.querySelector('[aria-describedby="tm-tip"]');
    if (owner) owner.removeAttribute("aria-describedby");
    pinned = false;
    if (current) current.classList.remove("tm-active");
    clearSameFam();
    current = null;
  }
  function jump(spanId) {
    var t = eqById[spanId] || (function () {
      for (var k in D.o) if (D.o[k][4] === spanId) { var n = document.querySelector('[data-tm-o="' + k + '"]'); if (n) return n; }
      return null;
    })();
    if (!t) return;
    hide();
    t.scrollIntoView({ behavior: "smooth", block: "center" });
    t.classList.add("tm-flash");
    setTimeout(function () { t.classList.remove("tm-flash"); }, 1600);
  }

  if (has("tooltip") || has("margin") || has("legend")) {
    document.addEventListener("pointerover", function (ev) {
      if (pinned) return;
      var n = ev.target.closest && ev.target.closest(SEL);
      if (n) show(n); else if (!tip.contains(ev.target)) hide();
    });
    document.addEventListener("click", function (ev) {
      var j = ev.target.closest && ev.target.closest("[data-jump]");
      if (j) { ev.preventDefault(); jump(j.getAttribute("data-jump")); return; }
      var b = ev.target.closest && ev.target.closest(".tm-crumbs button");
      if (b) { var lv = levels[+b.getAttribute("data-lv")]; if (lv) { pinned = true; show(lv, levels); } return; }
      var n = ev.target.closest && ev.target.closest(SEL);
      if (n) { pinned = true; show(n); } else if (!tip.contains(ev.target)) hide();
    });
    document.addEventListener("focusin", function (ev) {
      var n = ev.target.closest && ev.target.closest(".tm-eq,.tm-mention");
      if (!n) return;
      pinned = false; // a new focus target replaces whatever was pinned, even if it has no gloss
      show(n);
      if (tip.hidden || !n.contains(current)) hide();
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { hide(); return; }
      var c = document.activeElement;
      if (!c || !c.classList || !c.classList.contains("tm-eq")) return;
      var syms = Array.prototype.slice.call(c.querySelectorAll("[data-tm-o]"));
      if (!syms.length) return;
      var at = current && c.contains(current) ? current : null;
      var i = at ? syms.indexOf(at.closest("[data-tm-o]") || at) : -1;
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        ev.preventDefault();
        i = ev.key === "ArrowRight" ? (i + 1) % syms.length : (i <= 0 ? syms.length - 1 : i - 1);
        pinned = true; show(syms[i]); announce();
      } else if (ev.key === "ArrowUp" && levels.length && li + 1 < levels.length) {
        ev.preventDefault(); pinned = true; show(levels[li + 1], levels); announce();
      } else if (ev.key === "ArrowDown" && levels.length && li > 0) {
        ev.preventDefault(); pinned = true; show(levels[li - 1], levels); announce();
      }
    });
    window.addEventListener("resize", function () { if (current && !tip.hidden) place(current); });
  }

  // ---------------------------------------------------------------- margin / legend
  Object.keys(eqById).forEach(function (id) {
    var c = eqById[id], e = D.e[id];
    if (!e || !e.d) return;
    if (has("margin") && e.g) {
      var a = document.createElement("aside");
      a.className = "tm-side";
      a.innerHTML = rich(e.g) + (e.i ? '<span class="tm-side-intent">' + rich(e.i) + "</span>" : "");
      c.insertAdjacentElement("afterend", a);
    }
    if (has("legend") && e.f && e.f.length && !e.nl) {
      var items = e.f.map(function (fi) {
        var f = D.f[fi], s = f.s[0] || {};
        return s.g ? '<span class="tm-legend-item">' + tex(f.k) + ": " + rich(s.g) + "</span>" : null;
      }).filter(Boolean);
      if (items.length) {
        var l = document.createElement("p");
        l.className = "tm-legend";
        l.innerHTML = "<span>where</span> " + items.join("");
        c.insertAdjacentElement("afterend", l);
      }
    }
  });

  // ---------------------------------------------------------------- marginalia links
  function lit(id, on) {
    document.querySelectorAll('[data-tm-a="' + id + '"]').forEach(function (n) { n.classList.toggle("tm-lit", on); });
  }
  document.addEventListener("pointerover", function (ev) {
    var n = ev.target.closest && ev.target.closest("[data-tm-a]");
    if (n) lit(n.getAttribute("data-tm-a"), true);
  });
  document.addEventListener("pointerout", function (ev) {
    var n = ev.target.closest && ev.target.closest("[data-tm-a]");
    if (n) lit(n.getAttribute("data-tm-a"), false);
  });

  // ---------------------------------------------------------------- nomenclature
  if (has("nomenclature")) {
    var host = document.getElementById("texmine-nomenclature");
    if (!host) {
      host = document.createElement("section");
      host.id = "texmine-nomenclature";
      (document.querySelector("article") || document.querySelector("main") || document.body).appendChild(host);
    }
    var rows = D.f.filter(function (f) { return f.src !== "builtin" && f.s.length; }).map(function (f) {
      var s = f.s.map(function (x) {
        var sc = (f.s.length > 1 && x.sc !== "all" && x.sc && x.sc.join) ? '<span class="tm-scope">§' + x.sc.join(", §") + "</span>" : "";
        return rich(x.g) + sc;
      }).join("<br>");
      var link = f.first ? ' <a href="#" data-jump="' + esc(f.first) + '">↗</a>' : "";
      return "<tr><td>" + tex(f.k) + "</td><td>" + s + "</td><td>" + esc((f.sec || []).filter(Boolean)[0] || "") + link + "</td></tr>";
    });
    host.innerHTML = "<h2>Notation</h2><table class=\"tm-nomenclature\"><thead><tr><th>symbol</th><th>meaning</th><th>introduced</th></tr></thead><tbody>" + rows.join("") + "</tbody></table>";
  }
  }
})();
