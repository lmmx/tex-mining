"""Renderers for interactive TeX/KaTeX tooltips, \\htmlData sub-spans, and inline notation keys.

Modes:
- `tooltip` (trust:false safe): leaves raw TeX intact; wraps annotated math with
  an accessible `?` info button + `data-tex-expr` / `data-tex-sym` hooks and
  zero-JS `title` fallback.
- `subspan` (trust:true KaTeX): additionally instruments individual symbols inside
  TeX with `\\htmlData{tex-sym=<id>}{...}` (idempotently stripping prior wrappers
  and respecting non-overlapping AST symbol spans so math spacing is preserved).
- `inline` (zero JS): injects collapsible `<details class="tex-inline-key">` blocks
  directly after annotated display equations inside idempotent marker comments.
"""

from __future__ import annotations

import html
import re
from typing import Any

from tex_mining.schemas import DocumentCatalog, ExpressionRecord
from tex_mining.tex_ast import strip_katex_html_wrappers

_INLINE_MARKER_RE = re.compile(
    r"\n?<!--\s*tex-mining:begin\s+kind=inline-key\b[^>]*-->.*?<!--\s*tex-mining:end\s*-->\n?",
    re.DOTALL,
)


def _strip_existing_inline_keys(text: str) -> str:
    return _INLINE_MARKER_RE.sub("\n", text)


def instrument_tex_subspans(
    raw_tex: str,
    expr: ExpressionRecord,
    catalog: DocumentCatalog,
    annotated_symbol_ids: set[str],
) -> str:
    """Instrument atomic symbols inside a TeX expression with KaTeX `\\htmlData{tex-sym=...}{...}`.

    Idempotent: strips any previous `\\htmlData{tex-sym=...}` wrappers first.
    Safety: only wraps non-overlapping symbol spans recorded by the AST miner;
    never wraps bare binary/relation operators so KaTeX spacing stays intact.
    """
    clean_tex = strip_katex_html_wrappers(raw_tex)

    # Collect non-overlapping symbol occurrences for this expression
    hits: list[tuple[int, int, str]] = []
    for sym in catalog.symbols:
        if sym.symbol_id not in annotated_symbol_ids:
            continue
        for occ in sym.occurrences:
            if occ.expr_id == expr.expr_id:
                if 0 <= occ.start < occ.end <= len(clean_tex):
                    hits.append((occ.start, occ.end, sym.symbol_id))

    if not hits:
        return clean_tex

    # Sort by start ascending, longer spans first on tie; filter overlaps
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    selected: list[tuple[int, int, str]] = []
    last_end = -1
    for start, end, sid in hits:
        if start < last_end:
            continue
        # Guard: avoid wrapping immediately after \left, \right, \begin, \end
        prefix = clean_tex[max(0, start - 8) : start]
        if re.search(r"\\(?:left|right|begin|end)\s*$", prefix):
            continue
        selected.append((start, end, sid))
        last_end = end

    # Splice from right to left to keep offsets valid
    out = clean_tex
    for start, end, sid in reversed(selected):
        frag = out[start:end]
        # Ensure we don't break unbraced subscripts/superscripts like x_i -> wrap cleanly
        wrapped = f"\\htmlData{{tex-sym={sid}}}{{{frag}}}"
        out = out[:start] + wrapped + out[end:]
    return out


def render_tooltips(
    source_text: str,
    catalog: DocumentCatalog,
    annotations: list[dict[str, Any]],
    *,
    subspan: bool = False,
    include_inline_triggers: bool = True,
    badge_text: str = "?",
) -> str:
    """Render annotated math spans with accessible hover/click tooltip wrappers.

    When `subspan=False` (default): `trust: false` safe — raw TeX is untouched.
    When `subspan=True`: instruments symbols inside TeX with `\\htmlData{tex-sym=...}{...}`
    (requires KaTeX `trust: true`).
    """
    sym_ann = {
        str(r["symbol_id"]): r
        for r in annotations
        if r.get("kind") == "symbol" and r.get("symbol_id")
    }
    expr_ann = {
        str(r["expr_id"]): r
        for r in annotations
        if r.get("kind") == "expression" and r.get("expr_id")
    }
    annotated_sym_ids = set(sym_ann.keys())

    # Apply replacements from right to left using exact catalog offsets
    edits: list[tuple[int, int, str]] = []
    for expr in catalog.expressions:
        has_expr = expr.expr_id in expr_ann
        has_sym = any(sid in annotated_sym_ids for sid in expr.symbol_ids)
        if not has_expr and not has_sym:
            continue
        if (not expr.display) and (not include_inline_triggers):
            continue

        # Determine fallback title gloss
        if has_expr:
            short_gloss = str(expr_ann[expr.expr_id].get("short_gloss", ""))
        else:
            first_sym = next((sid for sid in expr.symbol_ids if sid in sym_ann), None)
            short_gloss = str(sym_ann[first_sym].get("short_gloss", "")) if first_sym else ""

        original_slice = source_text[expr.start : expr.end]
        if subspan and expr.delimiter in {"$", "$$", "\\(", "\\["}:
            new_inner = instrument_tex_subspans(expr.raw_tex, expr, catalog, annotated_sym_ids)
            rel_inner_start = expr.inner_start - expr.start
            rel_inner_end = expr.inner_end - expr.start
            math_chunk = original_slice[:rel_inner_start] + new_inner + original_slice[rel_inner_end:]
        else:
            math_chunk = original_slice

        safe_title = html.escape(short_gloss, quote=True)
        sym_attr = ""
        if expr.is_trivial_single_symbol and expr.symbol_ids and expr.symbol_ids[0] in annotated_sym_ids:
            sym_attr = f' data-tex-sym="{html.escape(expr.symbol_ids[0], quote=True)}"'

        btn = (
            f'<button type="button" class="tex-ann-trigger" '
            f'data-tex-target="{html.escape(expr.expr_id, quote=True)}" '
            f'aria-label="Explain notation: {safe_title}" '
            f'title="{safe_title}">{html.escape(badge_text)}</button>'
        )

        if expr.display:
            replacement = (
                f'<div class="tex-ann tex-ann--display" '
                f'data-tex-expr="{html.escape(expr.expr_id, quote=True)}"'
                f' id="tex-{html.escape(expr.expr_id, quote=True)}">\n'
                f"{math_chunk}\n"
                f"{btn}\n"
                f"</div>"
            )
        else:
            replacement = (
                f'<span class="tex-ann tex-ann--inline" '
                f'data-tex-expr="{html.escape(expr.expr_id, quote=True)}"{sym_attr} '
                f'title="{safe_title}">'
                f"{math_chunk}{btn}"
                f"</span>"
            )
        edits.append((expr.start, expr.end, replacement))

    out = source_text
    for start, end, repl in sorted(edits, key=lambda e: e[0], reverse=True):
        out = out[:start] + repl + out[end:]
    return out


def render_inline_keys(
    source_text: str,
    catalog: DocumentCatalog,
    annotations: list[dict[str, Any]],
) -> str:
    """Inject zero-JS collapsible `<details class="tex-inline-key">` blocks after display equations.

    Idempotent: strips previous `tex-mining:begin kind=inline-key` blocks before inserting.
    """
    sym_ann = {
        str(r["symbol_id"]): r
        for r in annotations
        if r.get("kind") == "symbol" and r.get("symbol_id")
    }
    expr_ann = {
        str(r["expr_id"]): r
        for r in annotations
        if r.get("kind") == "expression" and r.get("expr_id")
    }
    sym_cat = {s.symbol_id: s for s in catalog.symbols}

    edits: list[tuple[int, str]] = []
    for expr in catalog.expressions:
        if not expr.display:
            continue
        eann = expr_ann.get(expr.expr_id)
        sym_items = [sym_ann[sid] for sid in expr.symbol_ids if sid in sym_ann]
        if not eann and not sym_items:
            continue

        lines = [
            f"\n<!-- tex-mining:begin kind=inline-key id={expr.expr_id} -->",
            f'<details class="tex-inline-key" data-tex-expr="{html.escape(expr.expr_id, quote=True)}">',
            "<summary>Notation &amp; meaning</summary>",
        ]
        if eann:
            summary_txt = html.escape(str(eann.get("short_gloss", "")))
            role_txt = html.escape(str(eann.get("global_role", "")))
            if summary_txt:
                lines.append(f"<p><strong>Summary:</strong> {summary_txt}</p>")
            if role_txt:
                lines.append(f"<p>{role_txt}</p>")
        if sym_items:
            lines.append('<ul class="tex-inline-key__symbols">')
            for s in sym_items:
                sid = str(s["symbol_id"])
                tex = s.get("canonical_tex") or (sym_cat[sid].canonical_tex if sid in sym_cat else "")
                gloss = html.escape(str(s.get("short_gloss", "")))
                lines.append(f"<li><code>{html.escape(str(tex))}</code> — {gloss}</li>")
            lines.append("</ul>")
        lines.append("</details>")
        lines.append("<!-- tex-mining:end -->\n")

        edits.append((expr.end, "\n".join(lines)))

    out = source_text
    for pos, block in sorted(edits, key=lambda e: e[0], reverse=True):
        out = out[:pos] + block + out[pos:]
    return _strip_existing_inline_keys(out) if not edits else out
