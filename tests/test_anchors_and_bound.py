"""Tests for bound-variable detection, anchor mining, co-occurrence planning, and anti-tautology checks."""

from __future__ import annotations

import json
from pathlib import Path

from texmine import anchors, catalog, document
from texmine.cli import main as cli_main
from texmine.merge import Report, _text_field
from texmine.plan import plan as plan_jobs

EXAMPLE = Path(__file__).parent.parent / "examples" / "random-walks" / "random-walks.md"


def test_bound_dummy_variables_tagged_and_skipped_when_undefined() -> None:
    md = r"""
# Sums and Quantifiers

Let $f$ be a real function on $S$. Then

$$
\sum_{i=1}^{n} f(a_i) + \int_{0}^{1} g(t) \, \mathrm{d}t
$$

and for every element $\forall u \in S$, the set $\{ w \in S \mid f(w) > 0 \}$ is nonempty.
"""
    doc = document.load("bound.md", text=md, fmt="md")
    cat = catalog.build(doc)
    fams = cat["families"]

    for dummy in ("i", "t", "u", "w"):
        assert dummy in fams
        assert fams[dummy]["only_bound"] is True
        assert "bound-only" in fams[dummy]["flags"]
        assert fams[dummy]["needs_llm"] is False

    for free in ("f", "S", "g"):
        assert fams[free]["only_bound"] is False
        assert fams[free]["needs_llm"] is True


def test_mine_anchors_detects_long_recall_gap_and_complexity() -> None:
    parts = [
        "# Setup\n\nLet $\\mathcal{X}$ be the finite state space and $P$ the transition matrix.\n",
    ]
    for k in range(1, 9):
        parts.append(f"Intervening prose paragraph number {k} explaining intuition without symbols.\n")
    parts.append(
        "# Later Section\n\nTheorem: Returning to $\\mathcal{X}$ and $P$, we obtain\n\n"
        "$$\n\\hat{H}(\\pi) = -\\sum_{k=1}^{n} \\pi_k \\log(\\pi_k P_{k,1}) + \\frac{\\alpha}{\\beta}\n$$\n"
    )
    doc = document.load("gap.md", text="\n".join(parts), fmt="md")
    cat = catalog.build(doc)

    report = anchors.mine_anchors(cat, recall_gap_blocks=6)
    assert report["candidate_count"] >= 1
    assert any(
        any("long-recall-gap" in s for s in c["signals"])
        for c in report["candidates"]
    )
    assert report["recommended_budget"] >= 1


def test_cooccurrence_clustering_and_plan_grouping(tmp_path: Path) -> None:
    doc = document.load(str(EXAMPLE))
    cat = catalog.build(doc)

    jobs_co = plan_jobs(cat, str(tmp_path / "co"), batch_size=6, stages=(1,), grouping="cooccur")
    jobs_sec = plan_jobs(cat, str(tmp_path / "sec"), batch_size=6, stages=(1,), grouping="section")

    keys_co = {it["key"] for j in jobs_co for it in j["items"]}
    keys_sec = {it["key"] for j in jobs_sec for it in j["items"]}
    expected = {k for k, f in cat["families"].items() if f["needs_llm"]}
    assert keys_co == expected
    assert keys_sec == expected


def test_anti_tautology_warning_in_merge() -> None:
    rep = Report()
    _text_field(rep, "F001", "x", "senses[0].gloss", "The variable x.", 90)
    assert rep.ok() is True  # warning, not hard error
    assert any("tautological" in w["message"] for w in rep.warnings)


def test_cli_anchors_subcommand(tmp_path: Path) -> None:
    out_json = tmp_path / "anchors.json"
    wd = tmp_path / "wd"
    rc = cli_main(["anchors", str(EXAMPLE), "--workdir", str(wd), "-o", str(out_json)])
    assert rc == 0
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert "recommended_budget" in data and "candidates" in data
