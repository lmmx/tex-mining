"""Sidecar JSON bundle generator and progressive-enhancement asset exporter."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from tex_mining.schemas import DocumentCatalog

_ASSETS_DIR = Path(__file__).parent / "assets"


def build_sidecar_bundle(
    catalog: DocumentCatalog,
    annotations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Combine deterministic catalog metadata + LLM annotations into a runtime JSON bundle."""
    sec_by_id = {s.section_id: s for s in catalog.sections}
    sym_cat = {s.symbol_id: s for s in catalog.symbols}
    expr_cat = {e.expr_id: e for e in catalog.expressions}

    symbols_out: dict[str, dict[str, Any]] = {}
    expressions_out: dict[str, dict[str, Any]] = {}
    asides_out: list[dict[str, Any]] = []

    for rec in annotations:
        kind = rec.get("kind")
        if kind == "symbol":
            sid = str(rec.get("symbol_id", ""))
            if not sid:
                continue
            srec = sym_cat.get(sid)
            first_sec = ""
            if srec and srec.sections_present:
                sec = sec_by_id.get(srec.sections_present[0])
                first_sec = " / ".join(sec.heading_path) if sec else srec.sections_present[0]
            symbols_out[sid] = {
                "symbol_id": sid,
                "tex": rec.get("canonical_tex") or (srec.canonical_tex if srec else ""),
                "short_gloss": rec.get("short_gloss", ""),
                "global_role": rec.get("global_role", ""),
                "domain_or_type": rec.get("domain_or_type", ""),
                "first_defined_hint": rec.get("first_defined_hint") or first_sec,
                "best_definition_expr_id": srec.best_definition_expr_id if srec else None,
                "occurrence_count": srec.occurrence_count if srec else 0,
                "scope_overrides": rec.get("scope_overrides", []),
            }
        elif kind == "expression":
            eid = str(rec.get("expr_id", ""))
            if not eid:
                continue
            erec = expr_cat.get(eid)
            expressions_out[eid] = {
                "expr_id": eid,
                "tex": erec.raw_tex if erec else "",
                "display": erec.display if erec else False,
                "section_id": erec.section_id if erec else "",
                "short_gloss": rec.get("short_gloss", ""),
                "global_role": rec.get("global_role", ""),
                "symbol_ids": erec.symbol_ids if erec else [],
                "sub_spans": [
                    {
                        "span_id": sp.span_id,
                        "parent_span_id": sp.parent_span_id,
                        "kind": sp.kind,
                        "tex": sp.tex,
                        "gloss": (rec.get("sub_span_glosses") or {}).get(sp.span_id, ""),
                        "symbol_ids": sp.symbol_ids,
                    }
                    for sp in (erec.sub_spans if erec else [])
                ],
                "local_symbol_notes": rec.get("local_symbol_notes", {}),
            }
        elif kind == "aside":
            asides_out.append(rec)

    # Also expose trivial single-symbol expressions directly so hover lookup always resolves
    for expr in catalog.expressions:
        if expr.expr_id not in expressions_out and expr.symbol_ids:
            primary_sym = symbols_out.get(expr.symbol_ids[0])
            if primary_sym:
                expressions_out[expr.expr_id] = {
                    "expr_id": expr.expr_id,
                    "tex": expr.raw_tex,
                    "display": expr.display,
                    "section_id": expr.section_id,
                    "short_gloss": primary_sym["short_gloss"],
                    "global_role": primary_sym["global_role"],
                    "symbol_ids": expr.symbol_ids,
                    "sub_spans": [],
                    "local_symbol_notes": {},
                    "inherited_from_symbol": expr.symbol_ids[0],
                }

    return {
        "schema_version": catalog.schema_version,
        "source_path": catalog.source_path,
        "source_sha256": catalog.source_sha256,
        "symbols": symbols_out,
        "expressions": expressions_out,
        "asides": asides_out,
    }


def export_runtime_assets(output_dir: Path | str) -> list[Path]:
    """Copy self-contained zero-dependency CSS and JS runtime assets to output_dir."""
    dest = Path(output_dir)
    dest.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for name in ("tex-annotations.css", "tex-annotations.js"):
        src = _ASSETS_DIR / name
        if src.exists():
            target = dest / name
            shutil.copyfile(src, target)
            copied.append(target)
    return copied
