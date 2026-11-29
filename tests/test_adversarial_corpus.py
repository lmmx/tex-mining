"""Parametrised cross-engine adversarial test suite.

Runs every fixture in ``tests/fixtures/adversarial/`` against its sibling
``.expect.json`` on *both* ``texmine`` and ``tex_mining`` so engine convergence
decisions rest on reproducible evidence rather than opinion.

Known gaps on either engine are marked ``xfail(strict=True)`` with a short
reason; fixing a gap removes the xfail in the same commit.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tex_mining.symbol_miner import mine_document as mine_tex_mining
from texmine import catalog as texmine_catalog
from texmine import document as texmine_document

ADV_DIR = Path(__file__).parent / "fixtures" / "adversarial"


def _discover_fixtures() -> list[tuple[str, Path, Path]]:
    out: list[tuple[str, Path, Path]] = []
    for exp in sorted(ADV_DIR.glob("*.expect.json")):
        stem = exp.name[: -len(".expect.json")]
        src = next((p for p in (ADV_DIR / f"{stem}.md", ADV_DIR / f"{stem}.html") if p.exists()), None)
        if src is not None:
            out.append((stem, src, exp))
    return out


FIXTURES = _discover_fixtures()


def _run_texmine(src: Path) -> dict[str, Any]:
    doc = texmine_document.load(str(src))
    cat = texmine_catalog.build(doc)
    return {
        "spans": [s["tex"].strip() for s in cat["spans"]],
        "display_count": sum(1 for s in cat["spans"] if s["kind"] == "display"),
        "parse_errors": len(cat["errors"]),
        "symbols": set(cat["families"].keys()),
        "subexprs": {x["tex"].strip() for x in cat["subexprs"].values()},
        "bound_only": {k for k, f in cat["families"].items() if f.get("only_bound")},
        "font_collisions": {k for k, f in cat["families"].items() if f.get("collisions")},
        "prose_mentions": {m["letter"] for m in cat.get("mentions", [])},
        "sup_roles": {k: set(f.get("sup_roles", {}).keys()) for k, f in cat["families"].items()},
    }


def _run_tex_mining(src: Path) -> dict[str, Any]:
    cat = mine_tex_mining(src)
    return {
        "spans": [e.raw_tex.strip() for e in cat.expressions],
        "display_count": sum(1 for e in cat.expressions if e.display),
        "parse_errors": 0,
        "symbols": {s.canonical_tex for s in cat.symbols},
        "subexprs": {sp.tex.strip() for e in cat.expressions for sp in e.sub_spans},
        "bound_only": {s.canonical_tex for s in cat.symbols if s.only_bound},
        "font_collisions": set(),  # not yet implemented in tex_mining
        "prose_mentions": set(),  # not yet implemented in tex_mining
        "sup_roles": {},  # not yet implemented in tex_mining
    }


def _assert_expectations(res: dict[str, Any], expect: dict[str, Any]) -> None:
    if "spans" in expect:
        assert res["spans"] == [s.strip() for s in expect["spans"]]
    if "spans_must_include" in expect:
        for req in expect["spans_must_include"]:
            assert req.strip() in res["spans"]
    if "spans_must_not_contain_text" in expect:
        for forbidden in expect["spans_must_not_contain_text"]:
            assert all(forbidden not in s for s in res["spans"])
    if "display_count" in expect:
        assert res["display_count"] == expect["display_count"]
    if "parse_errors" in expect:
        assert res["parse_errors"] == expect["parse_errors"]
    if "must_include_symbols" in expect:
        for sym in expect["must_include_symbols"]:
            assert sym in res["symbols"], f"missing symbol {sym!r} in {sorted(res['symbols'])}"
    if "must_exclude_symbols" in expect:
        for sym in expect["must_exclude_symbols"]:
            assert sym not in res["symbols"], f"unexpected symbol {sym!r} in {sorted(res['symbols'])}"
    if "must_include_subexprs" in expect:
        for sub in expect["must_include_subexprs"]:
            assert sub in res["subexprs"], f"missing subexpr {sub!r} in {sorted(res['subexprs'])}"
    if "bound_only_symbols" in expect:
        for sym in expect["bound_only_symbols"]:
            assert sym in res["bound_only"], f"expected bound-only {sym!r}, got {sorted(res['bound_only'])}"
    if "font_collision_symbols" in expect:
        for sym in expect["font_collision_symbols"]:
            assert sym in res["font_collisions"], f"expected font collision {sym!r}, got {sorted(res['font_collisions'])}"
    if "prose_mentions_must_include" in expect:
        for letter in expect["prose_mentions_must_include"]:
            assert letter in res["prose_mentions"]
    if "prose_mentions_must_exclude" in expect:
        for letter in expect["prose_mentions_must_exclude"]:
            assert letter not in res["prose_mentions"]
    if "sup_roles_expected" in expect:
        for sym, role in expect["sup_roles_expected"].items():
            assert role in res["sup_roles"].get(sym, set()), f"for {sym!r}, expected role {role!r}, got {res['sup_roles'].get(sym)}"


XFAILS: dict[tuple[str, str], str] = {
    ("texmine", "015-bound-dummy-variables"): "texmine does not yet tag bound dummy variables (candidate for engine-convergence)",
    ("tex_mining", "003-code-comments-attrs"): "tex_mining does not mask HTML comments or tag attributes",
    ("tex_mining", "005-gitlab-math-delims"): "tex_mining does not scan GitLab $`...`$ or ```math fences",
    ("tex_mining", "006-html-entities-in-math"): "tex_mining does not html-unescape entities inside HTML math spans",
    ("tex_mining", "009-prose-mentions-and-articles"): "tex_mining does not mine bare prose symbol mentions",
    ("tex_mining", "010-font-collisions-and-confusables"): "tex_mining does not detect font collisions across E/\\mathrm{E}/\\mathcal{E}",
    ("tex_mining", "011-superscript-roles"): "tex_mining does not classify superscript roles (index vs power vs inverse)",
    ("tex_mining", "013-env-args-and-nested-sets"): "tex_mining leaks optional env alignment args ([r]/[t]) as symbols",
    ("tex_mining", "015-bound-dummy-variables"): "tex_mining only detects set-builder bound vars inside \\left\\{...\\right\\}",
    ("tex_mining", "017-inline-text-with-embedded-dollar"): "tex_mining inline $ scanner does not track brace depth across \\text{$...$}",
}


def _params() -> list[Any]:
    out = []
    for stem, src, exp in FIXTURES:
        for engine in ("texmine", "tex_mining"):
            marks = []
            reason = XFAILS.get((engine, stem))
            if reason:
                marks.append(pytest.mark.xfail(strict=True, reason=reason))
            out.append(pytest.param(engine, stem, src, exp, id=f"{engine}::{stem}", marks=marks))
    return out


@pytest.mark.parametrize(("engine", "stem", "src", "exp"), _params())
def test_adversarial_fixture(engine: str, stem: str, src: Path, exp: Path) -> None:
    expect = json.loads(exp.read_text(encoding="utf-8"))
    res = _run_texmine(src) if engine == "texmine" else _run_tex_mining(src)
    _assert_expectations(res, expect)
