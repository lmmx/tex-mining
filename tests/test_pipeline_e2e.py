from __future__ import annotations

import json
from pathlib import Path

from tex_mining.anchors import mine_anchors
from tex_mining.cli import main as cli_main
from tex_mining.planner import build_annotation_plan, plan_marginalia_packets
from tex_mining.renderers import (
    build_sidecar_bundle,
    export_runtime_assets,
    instrument_tex_subspans,
    render_inline_keys,
    render_marginalia,
    render_tooltips,
)
from tex_mining.schemas import write_jsonl
from tex_mining.symbol_miner import mine_document
from tex_mining.tex_ast import strip_katex_html_wrappers
from tex_mining.validator import validate_annotations

FIXTURE = Path(__file__).parent / "fixtures" / "sample_markov.md"


def test_symbol_mining_overloading_and_bound_detection() -> None:
    catalog = mine_document(FIXTURE)
    by_tex = {s.canonical_tex: s for s in catalog.symbols}

    # Core free symbols mined accurately
    assert r"\mathcal{X}" in by_tex
    assert r"\hat{H}" in by_tex
    assert "P" in by_tex
    assert "P_{ij}" in by_tex
    assert by_tex["P_{ij}"].base_symbol == "P"

    # Overloading suspect: T is redefined as temperature in Section 3 after operator in Section 1
    assert "T" in by_tex
    assert by_tex["T"].overloading_suspect is True

    # Bound dummy index k only appears inside \sum_{k=1}^n (and E_k compound)
    assert "k" in by_tex
    assert by_tex["k"].only_bound is True

    # Long recall gap detected for \mathcal{X} or P
    assert by_tex[r"\mathcal{X}"].max_recall_gap_paras >= 8


def test_planner_batching_isolation_and_idempotent_resume() -> None:
    catalog = mine_document(FIXTURE)
    plan1 = build_annotation_plan(catalog, max_batch_size=5)

    # T must be placed in an isolated symbol packet due to overloading suspicion
    iso_packets = [p for p in plan1["pass_1_symbols"] if p["isolated"]]
    assert any(p["payload"]["canonical_tex"] == "T" for p in iso_packets)

    # Normal co-occurring symbols are batched
    batch_packets = [p for p in plan1["pass_1_symbols"] if not p["isolated"]]
    assert len(batch_packets) >= 1

    # Complex display equations are isolated (1 target per packet)
    assert len(plan1["pass_2_expressions"]) >= 3
    assert all(p["isolated"] and len(p["target_ids"]) == 1 for p in plan1["pass_2_expressions"])

    # Simulate completing Pass 1 for all symbols and check idempotent skip
    fake_sym_annotations = []
    for pkt in plan1["pass_1_symbols"]:
        if pkt["isolated"]:
            fake_sym_annotations.append(
                {
                    "kind": "symbol",
                    "symbol_id": pkt["payload"]["symbol_id"],
                    "canonical_tex": pkt["payload"]["canonical_tex"],
                    "short_gloss": "Transition operator in Sec 1; temperature in Sec 3.",
                    "global_role": "Overloaded symbol disambiguated by section scope.",
                    "single_meaning_confirmed": False,
                    "scope_overrides": [{"section_id": "sec_03_thermal-relaxation-and-entropy", "short_gloss": "Temperature parameter"}],
                    "content_hash": pkt["content_hash"],
                }
            )
        else:
            for item in pkt["payload"]["symbols"]:
                fake_sym_annotations.append(
                    {
                        "kind": "symbol",
                        "symbol_id": item["symbol_id"],
                        "canonical_tex": item["canonical_tex"],
                        "short_gloss": f"Meaning of {item['canonical_tex']} in the Markov chain model.",
                        "global_role": f"Used across {item['occurrence_count']} occurrences in the notes.",
                        "content_hash": item["content_hash"],
                    }
                )

    plan2 = build_annotation_plan(catalog, existing_annotations=fake_sym_annotations, max_batch_size=5)
    # Pass 1 should now have 0 remaining packets (100% cached!)
    assert plan2["pass_1_symbols"] == []
    # Pass 2 packets should now be seeded with constituent symbol glosses!
    assert any(p["payload"]["constituent_symbol_glosses"] for p in plan2["pass_2_expressions"])


def test_anchors_and_marginalia_plan() -> None:
    catalog = mine_document(FIXTURE)
    report = mine_anchors(catalog, recall_gap_paras=6)
    assert report["candidate_count"] >= 2
    assert any("long_recall_gap" in " ".join(c["signals"]) for c in report["candidates"])

    mplan = plan_marginalia_packets(catalog, recall_gap_paras=6)
    assert mplan["triage_packet"]["packet_type"] == "aside_triage"
    assert len(mplan["draft_packets"]) >= 1
    assert all(p["isolated"] for p in mplan["draft_packets"])


def test_validator_catches_hallucinations_tautologies_and_unbalanced_tex() -> None:
    catalog = mine_document(FIXTURE)
    first_sym = next(s for s in catalog.symbols if not s.only_bound)
    first_disp = next(e for e in catalog.expressions if e.display)

    bad_annotations = [
        {
            "kind": "symbol",
            "symbol_id": first_sym.symbol_id,
            "canonical_tex": first_sym.canonical_tex,
            "short_gloss": "The variable x.",  # tautology
            "global_role": "Broken $unclosed math",  # unbalanced $
        },
        {
            "kind": "expression",
            "expr_id": first_disp.expr_id,
            "short_gloss": "Defines the transition step cleanly.",
            "sub_span_glosses": {"nonexistent.s99": "hallucinated"},
            "local_symbol_notes": {"sym_fake_0000": "not in expr"},
        },
    ]
    report = validate_annotations(catalog, bad_annotations, require_full_symbol_coverage=False)
    codes = {i["code"] for i in report["issues"]}
    assert report["ok"] is False
    assert "tautological_gloss" in codes
    assert "unbalanced_dollars" in codes
    assert "hallucinated_span_id" in codes
    assert "ungrounded_symbol_ref" in codes


def test_renderers_and_cli_roundtrip(tmp_path: Path) -> None:
    catalog = mine_document(FIXTURE)
    source_text = FIXTURE.read_text(encoding="utf-8")

    # Build valid annotations for all free symbols, first display expr, and 1 aside
    annotations = []
    for s in catalog.symbols:
        if s.only_bound:
            continue
        annotations.append(
            {
                "kind": "symbol",
                "symbol_id": s.symbol_id,
                "canonical_tex": s.canonical_tex,
                "short_gloss": f"Mathematical entity {s.canonical_tex} in the chain.",
                "global_role": "Core symbol tracked across sections.",
                "single_meaning_confirmed": True,
            }
        )
    disp_expr = next(e for e in catalog.expressions if e.display)
    annotations.append(
        {
            "kind": "expression",
            "expr_id": disp_expr.expr_id,
            "short_gloss": "Defines one-step evolution of a state distribution under P.",
            "global_role": "Establishes the linear operator used throughout Section 2.",
        }
    )
    annotations.append(
        {
            "kind": "aside",
            "aside_id": "aside_001",
            "anchor_id": f"anc_{catalog.paragraphs[-1].para_id}",
            "para_id": catalog.paragraphs[-1].para_id,
            "aside_type": "recall",
            "title": "Recall state space and matrix",
            "body": "Both the state space and transition matrix were defined in the opening section.",
            "placement": "collapsible",
            "referenced_symbols": [catalog.symbols[0].symbol_id],
        }
    )

    # 1. Validate passes with 0 errors
    val = validate_annotations(catalog, annotations)
    assert val["ok"] is True

    # 2. Subspan instrumentation is idempotent
    ann_ids = {s.symbol_id for s in catalog.symbols if not s.only_bound}
    inst1 = instrument_tex_subspans(disp_expr.raw_tex, disp_expr, catalog, ann_ids)
    assert "\\htmlData{tex-sym=" in inst1
    assert strip_katex_html_wrappers(inst1) == disp_expr.raw_tex
    inst2 = instrument_tex_subspans(inst1, disp_expr, catalog, ann_ids)
    assert inst2 == inst1

    # 3. Tooltip, subspan, inline, and marginalia renderers produce clean output
    tt = render_tooltips(source_text, catalog, annotations, subspan=False)
    assert "tex-ann-trigger" in tt and "\\htmlData" not in tt
    ss = render_tooltips(source_text, catalog, annotations, subspan=True)
    assert "\\htmlData{tex-sym=" in ss
    ik = render_inline_keys(source_text, catalog, annotations)
    assert "<details class=\"tex-inline-key\"" in ik
    for style in ("aside-block", "tufte-html", "markdown-admonition"):
        mg = render_marginalia(source_text, catalog, annotations, style=style)
        assert "tex-mining:begin kind=aside id=aside_001" in mg

    # 4. Sidecar + assets export
    bundle = build_sidecar_bundle(catalog, annotations)
    assert disp_expr.expr_id in bundle["expressions"]
    copied = export_runtime_assets(tmp_path / "assets")
    assert len(copied) == 2

    # 5. CLI end-to-end smoke test
    cat_path = tmp_path / "catalog.json"
    ann_path = tmp_path / "annotations.jsonl"
    out_sidecar = tmp_path / "sidecar.json"
    assert cli_main(["mine", str(FIXTURE), "-o", str(cat_path)]) == 0
    write_jsonl(ann_path, annotations)
    assert cli_main(["validate", str(cat_path), str(ann_path)]) == 0
    assert cli_main(["render", str(cat_path), str(ann_path), "--mode", "sidecar", "-o", str(out_sidecar)]) == 0
    loaded = json.loads(out_sidecar.read_text(encoding="utf-8"))
    assert len(loaded["symbols"]) >= 5
