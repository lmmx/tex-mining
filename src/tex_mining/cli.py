"""Unified CLI for deterministic TeX/KaTeX symbol mining, planning, validation, and rendering."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from tex_mining.anchors import mine_anchors
from tex_mining.planner import build_annotation_plan, plan_marginalia_packets
from tex_mining.renderers import (
    build_sidecar_bundle,
    export_runtime_assets,
    render_inline_keys,
    render_marginalia,
    render_tooltips,
)
from tex_mining.schemas import (
    DocumentCatalog,
    ExpressionRecord,
    ParagraphInfo,
    SectionInfo,
    SubExpressionSpan,
    SymbolOccurrence,
    SymbolRecord,
    read_jsonl,
)
from tex_mining.symbol_miner import mine_document
from tex_mining.validator import validate_annotations


def load_catalog(path: Path) -> DocumentCatalog:
    """Deserialize a DocumentCatalog JSON file back into typed dataclasses."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return DocumentCatalog(
        schema_version=raw["schema_version"],
        source_path=raw["source_path"],
        source_format=raw["source_format"],
        source_sha256=raw["source_sha256"],
        total_words=raw["total_words"],
        macros=raw["macros"],
        sections=[SectionInfo(**s) for s in raw["sections"]],
        paragraphs=[ParagraphInfo(**p) for p in raw["paragraphs"]],
        expressions=[
            ExpressionRecord(
                **{
                    **e,
                    "sub_spans": [SubExpressionSpan(**sp) for sp in e.get("sub_spans", [])],
                }
            )
            for e in raw["expressions"]
        ],
        symbols=[
            SymbolRecord(
                **{
                    **s,
                    "occurrences": [SymbolOccurrence(**o) for o in s.get("occurrences", [])],
                }
            )
            for s in raw["symbols"]
        ],
    )


def _write_json(path: Path | None, obj: Any) -> None:
    text = json.dumps(obj, indent=2, ensure_ascii=False)
    if path is None:
        sys.stdout.write(text + "\n")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")


def cmd_mine(args: argparse.Namespace) -> int:
    catalog = mine_document(args.input, source_format=args.format)
    _write_json(Path(args.output) if args.output else None, catalog.to_dict())
    if args.output:
        print(
            f"Mined {len(catalog.expressions)} math spans and {len(catalog.symbols)} canonical symbols "
            f"({sum(1 for s in catalog.symbols if s.overloading_suspect)} overloading suspects) -> {args.output}",
            file=sys.stderr,
        )
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog))
    existing = read_jsonl(Path(args.annotations)) if args.annotations else []
    if args.mode == "marginalia":
        plan = plan_marginalia_packets(
            catalog,
            existing_annotations=existing,
            recall_gap_paras=args.recall_gap,
            words_per_aside=args.words_per_aside,
        )
    else:
        plan = build_annotation_plan(
            catalog,
            existing_annotations=existing,
            max_batch_size=args.batch_size,
            include_bound_only=args.include_bound,
            min_inline_complexity=args.min_inline_complexity,
        )
    _write_json(Path(args.output) if args.output else None, plan)
    return 0


def cmd_anchors(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog))
    report = mine_anchors(
        catalog,
        recall_gap_paras=args.recall_gap,
        novel_burst_threshold=args.novel_burst,
        words_per_aside=args.words_per_aside,
    )
    _write_json(Path(args.output) if args.output else None, report)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog))
    annotations = read_jsonl(Path(args.annotations))
    report = validate_annotations(
        catalog,
        annotations,
        max_short_gloss_chars=args.max_short_gloss,
        max_asides=args.max_asides,
        require_full_symbol_coverage=not args.allow_partial,
    )
    _write_json(Path(args.output) if args.output else None, report)
    return 0 if report["ok"] else 1


def cmd_render(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog))
    annotations = read_jsonl(Path(args.annotations))
    source_path = Path(args.source) if args.source else Path(catalog.source_path)

    if args.mode == "sidecar":
        bundle = build_sidecar_bundle(catalog, annotations)
        out_path = Path(args.output) if args.output else None
        _write_json(out_path, bundle)
        if args.assets_dir:
            copied = export_runtime_assets(args.assets_dir)
            print(f"Exported runtime assets: {[str(p) for p in copied]}", file=sys.stderr)
        return 0

    source_text = source_path.read_text(encoding="utf-8")
    if args.mode == "tooltip":
        rendered = render_tooltips(
            source_text,
            catalog,
            annotations,
            subspan=False,
            include_inline_triggers=not args.display_only,
        )
    elif args.mode == "subspan":
        rendered = render_tooltips(
            source_text,
            catalog,
            annotations,
            subspan=True,
            include_inline_triggers=not args.display_only,
        )
    elif args.mode == "inline":
        rendered = render_inline_keys(source_text, catalog, annotations)
    elif args.mode in {"marginalia", "tufte-html", "aside-block", "markdown-admonition"}:
        style = args.aside_style if args.mode == "marginalia" else args.mode
        rendered = render_marginalia(source_text, catalog, annotations, style=style)
    else:
        raise SystemExit(f"Unsupported render mode: {args.mode}")

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    if args.sidecar_out:
        _write_json(Path(args.sidecar_out), build_sidecar_bundle(catalog, annotations))
    if args.assets_dir:
        export_runtime_assets(args.assets_dir)
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog))
    stats = {
        "source_path": catalog.source_path,
        "source_format": catalog.source_format,
        "total_words": catalog.total_words,
        "sections": len(catalog.sections),
        "paragraphs": len(catalog.paragraphs),
        "expressions_total": len(catalog.expressions),
        "expressions_display": sum(1 for e in catalog.expressions if e.display),
        "expressions_inline": sum(1 for e in catalog.expressions if not e.display),
        "symbols_total": len(catalog.symbols),
        "symbols_free": sum(1 for s in catalog.symbols if not s.only_bound),
        "symbols_only_bound": sum(1 for s in catalog.symbols if s.only_bound),
        "overloading_suspects": [
            {"symbol_id": s.symbol_id, "tex": s.canonical_tex, "reasons": s.overloading_reasons}
            for s in catalog.symbols
            if s.overloading_suspect
        ],
        "longest_recall_gaps": [
            {"symbol_id": s.symbol_id, "tex": s.canonical_tex, "max_gap_paras": s.max_recall_gap_paras}
            for s in sorted(catalog.symbols, key=lambda x: -x.max_recall_gap_paras)[:8]
            if s.max_recall_gap_paras > 0
        ],
        "macros": catalog.macros,
    }
    _write_json(None, stats)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tex-mining",
        description="Deterministic TeX/KaTeX symbol mining, planning, validation, and rendering.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_mine = sub.add_parser("mine", help="Deterministically mine math spans and symbols from a document.")
    p_mine.add_argument("input", help="Path to Markdown, HTML, or LaTeX document.")
    p_mine.add_argument("-o", "--output", help="Output catalog.json path (stdout if omitted).")
    p_mine.add_argument("--format", choices=["markdown", "html", "latex"], default=None)
    p_mine.set_defaults(func=cmd_mine)

    p_plan = sub.add_parser("plan", help="Create batched/isolated work packets from a catalog.")
    p_plan.add_argument("catalog", help="Path to catalog.json.")
    p_plan.add_argument("-a", "--annotations", help="Existing annotations.jsonl for idempotent resume.")
    p_plan.add_argument("--mode", choices=["symbols", "marginalia"], default="symbols")
    p_plan.add_argument("--batch-size", type=int, default=10)
    p_plan.add_argument("--include-bound", action="store_true")
    p_plan.add_argument("--min-inline-complexity", type=float, default=4.0)
    p_plan.add_argument("--recall-gap", type=int, default=8)
    p_plan.add_argument("--words-per-aside", type=int, default=350)
    p_plan.add_argument("-o", "--output", help="Output plan.json path (stdout if omitted).")
    p_plan.set_defaults(func=cmd_plan)

    p_anc = sub.add_parser("anchors", help="Mine readability-bottleneck anchors for marginalia/asides.")
    p_anc.add_argument("catalog", help="Path to catalog.json.")
    p_anc.add_argument("--recall-gap", type=int, default=8)
    p_anc.add_argument("--novel-burst", type=int, default=3)
    p_anc.add_argument("--words-per-aside", type=int, default=350)
    p_anc.add_argument("-o", "--output", help="Output anchors.json path (stdout if omitted).")
    p_anc.set_defaults(func=cmd_anchors)

    p_val = sub.add_parser("validate", help="Deterministically validate annotations.jsonl against catalog.json.")
    p_val.add_argument("catalog", help="Path to catalog.json.")
    p_val.add_argument("annotations", help="Path to annotations.jsonl.")
    p_val.add_argument("--max-short-gloss", type=int, default=260)
    p_val.add_argument("--max-asides", type=int, default=None)
    p_val.add_argument("--allow-partial", action="store_true")
    p_val.add_argument("-o", "--output", help="Output validation report JSON (stdout if omitted).")
    p_val.set_defaults(func=cmd_validate)

    p_ren = sub.add_parser("render", help="Render annotations in sidecar, tooltip, subspan, inline, or marginalia mode.")
    p_ren.add_argument("catalog", help="Path to catalog.json.")
    p_ren.add_argument("annotations", help="Path to annotations.jsonl.")
    p_ren.add_argument(
        "--mode",
        choices=["sidecar", "tooltip", "subspan", "inline", "marginalia", "tufte-html", "aside-block", "markdown-admonition"],
        default="sidecar",
    )
    p_ren.add_argument("--aside-style", choices=["aside-block", "tufte-html", "markdown-admonition"], default="aside-block")
    p_ren.add_argument("--source", help="Override source document path.")
    p_ren.add_argument("--display-only", action="store_true", help="Only attach '?' triggers to display equations.")
    p_ren.add_argument("--sidecar-out", help="Also emit runtime annotations.json to this path.")
    p_ren.add_argument("--assets-dir", help="Also copy tex-annotations.{css,js} to this directory.")
    p_ren.add_argument("-o", "--output", help="Output path (stdout if omitted).")
    p_ren.set_defaults(func=cmd_render)

    p_stats = sub.add_parser("stats", help="Print a concise summary of a mined catalog.json.")
    p_stats.add_argument("catalog", help="Path to catalog.json.")
    p_stats.set_defaults(func=cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
