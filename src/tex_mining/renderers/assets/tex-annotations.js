/**
 * tex-mining progressive-enhancement runtime (~3 KB, zero dependencies).
 *
 * Features:
 * - Hover/focus/click popovers for `?` expression triggers (`data-tex-target`)
 * - Nested exploration for KaTeX `\htmlData{tex-sym=...}` sub-spans (`data-tex-sym`)
 * - Breadcrumb switch between an atomic symbol and its enclosing equation
 * - IDE-style cross-document highlighting of all matching symbol occurrences
 * - Click/tap pinning, Escape dismissal, and viewport-clamped positioning
 *
 * Usage:
 *   <script src="tex-annotations.js" data-annotations-src="annotations.json" defer></script>
 */
(() => {
  "use strict";

  const scriptEl = document.currentScript;
  const srcUrl =
    (scriptEl && scriptEl.getAttribute("data-annotations-src")) ||
    "annotations.json";

  let bundle = null;
  let pinned = false;
  let activeSymbolId = null;

  const popover = document.createElement("div");
  popover.className = "tex-ann-popover";
  popover.setAttribute("role", "dialog");
  popover.setAttribute("aria-live", "polite");
  popover.hidden = true;
  document.body.appendChild(popover);

  function clearSymbolHighlights() {
    if (!activeSymbolId) return;
    document
      .querySelectorAll(`[data-tex-sym="${CSS.escape(activeSymbolId)}"]`)
      .forEach((el) => el.classList.remove("is-tex-sym-active"));
    activeSymbolId = null;
  }

  function highlightSymbol(symId) {
    clearSymbolHighlights();
    if (!symId) return;
    activeSymbolId = symId;
    document
      .querySelectorAll(`[data-tex-sym="${CSS.escape(symId)}"]`)
      .forEach((el) => el.classList.add("is-tex-sym-active"));
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function positionPopover(anchorEl) {
    const rect = anchorEl.getBoundingClientRect();
    popover.hidden = false;
    const pw = popover.offsetWidth;
    const ph = popover.offsetHeight;
    const margin = 10;
    let left = Math.min(
      Math.max(margin, rect.left),
      window.innerWidth - pw - margin
    );
    let top = rect.bottom + 8;
    if (top + ph > window.innerHeight - margin) {
      top = Math.max(margin, rect.top - ph - 8);
    }
    popover.style.left = `${left}px`;
    popover.style.top = `${top}px`;
  }

  function hidePopover() {
    pinned = false;
    popover.hidden = true;
    clearSymbolHighlights();
  }

  function showSymbol(symId, anchorEl, enclosingExprId) {
    if (!bundle || !bundle.symbols || !bundle.symbols[symId]) return;
    const sym = bundle.symbols[symId];
    highlightSymbol(symId);

    const crumbHtml = enclosingExprId
      ? `<button type="button" data-jump-expr="${escapeHtml(enclosingExprId)}">Equation</button> &rsaquo; <span>Symbol <code>${escapeHtml(sym.tex)}</code></span>`
      : `<span>Symbol <code>${escapeHtml(sym.tex)}</code></span>`;

    const defLink = sym.best_definition_expr_id
      ? `<a href="#tex-${escapeHtml(sym.best_definition_expr_id)}">First defined: ${escapeHtml(sym.first_defined_hint || sym.best_definition_expr_id)}</a>`
      : sym.first_defined_hint
      ? `<span>Defined in: ${escapeHtml(sym.first_defined_hint)}</span>`
      : "";

    popover.innerHTML = `
      <div class="tex-ann-popover__header">
        <div class="tex-ann-popover__crumb">${crumbHtml}</div>
        <button type="button" class="tex-ann-popover__close" aria-label="Close">&times;</button>
      </div>
      <p class="tex-ann-popover__short">${escapeHtml(sym.short_gloss)}</p>
      ${sym.global_role ? `<p class="tex-ann-popover__role">${escapeHtml(sym.global_role)}</p>` : ""}
      <div class="tex-ann-popover__meta">
        ${sym.domain_or_type ? `<span>Type: ${escapeHtml(sym.domain_or_type)}</span> &middot; ` : ""}
        ${defLink}
      </div>
    `;

    popover.querySelector(".tex-ann-popover__close").addEventListener("click", hidePopover);
    const upBtn = popover.querySelector("[data-jump-expr]");
    if (upBtn) {
      upBtn.addEventListener("click", () => showExpression(enclosingExprId, anchorEl));
    }
    positionPopover(anchorEl);
  }

  function showExpression(exprId, anchorEl) {
    if (!bundle || !bundle.expressions || !bundle.expressions[exprId]) return;
    const expr = bundle.expressions[exprId];
    clearSymbolHighlights();

    const chips = (expr.symbol_ids || [])
      .map((sid) => bundle.symbols && bundle.symbols[sid])
      .filter(Boolean)
      .map(
        (s) =>
          `<button type="button" class="tex-ann-chip" data-chip-sym="${escapeHtml(s.symbol_id)}"><code>${escapeHtml(s.tex)}</code></button>`
      )
      .join("");

    popover.innerHTML = `
      <div class="tex-ann-popover__header">
        <div class="tex-ann-popover__crumb"><span>${expr.display ? "Display equation" : "Expression"}</span></div>
        <button type="button" class="tex-ann-popover__close" aria-label="Close">&times;</button>
      </div>
      <p class="tex-ann-popover__short">${escapeHtml(expr.short_gloss)}</p>
      ${expr.global_role ? `<p class="tex-ann-popover__role">${escapeHtml(expr.global_role)}</p>` : ""}
      ${chips ? `<div class="tex-ann-popover__chips">${chips}</div>` : ""}
    `;

    popover.querySelector(".tex-ann-popover__close").addEventListener("click", hidePopover);
    popover.querySelectorAll("[data-chip-sym]").forEach((chip) => {
      const sid = chip.getAttribute("data-chip-sym");
      chip.addEventListener("mouseenter", () => highlightSymbol(sid));
      chip.addEventListener("click", () => showSymbol(sid, anchorEl, exprId));
    });
    positionPopover(anchorEl);
  }

  function bindEvents() {
    document.addEventListener("click", (ev) => {
      const trigger = ev.target.closest(".tex-ann-trigger");
      if (trigger) {
        ev.preventDefault();
        pinned = true;
        showExpression(trigger.getAttribute("data-tex-target"), trigger);
        return;
      }
      const symEl = ev.target.closest("[data-tex-sym]");
      if (symEl) {
        pinned = true;
        const enclosing = symEl.closest("[data-tex-expr]");
        showSymbol(
          symEl.getAttribute("data-tex-sym"),
          symEl,
          enclosing ? enclosing.getAttribute("data-tex-expr") : null
        );
        return;
      }
      if (!ev.target.closest(".tex-ann-popover")) {
        hidePopover();
      }
    });

    document.addEventListener("mouseover", (ev) => {
      if (pinned) return;
      const symEl = ev.target.closest("[data-tex-sym]");
      if (symEl) {
        const enclosing = symEl.closest("[data-tex-expr]");
        showSymbol(
          symEl.getAttribute("data-tex-sym"),
          symEl,
          enclosing ? enclosing.getAttribute("data-tex-expr") : null
        );
        return;
      }
      const trigger = ev.target.closest(".tex-ann-trigger");
      if (trigger) {
        showExpression(trigger.getAttribute("data-tex-target"), trigger);
      }
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") hidePopover();
    });
  }

  fetch(srcUrl)
    .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
    .then((data) => {
      bundle = data;
      bindEvents();
    })
    .catch((err) => {
      console.warn("[tex-mining] Could not load annotations sidecar:", err);
    });
})();
