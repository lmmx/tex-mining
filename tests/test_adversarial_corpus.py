"""Parametrised cross-engine adversarial test suite.

Runs every fixture in ``tests/fixtures/adversarial/`` against its sibling
``.expect.json`` on ``texmine`` (the retired ``tex_mining`` engine scored 8/17 here; see
lines/engine-convergence.md), so regressions
decisions rest on reproducible evidence rather than opinion.

Known gaps on either engine are marked ``xfail(strict=True)`` with a short
reason; fixing a gap removes the xfail in the same commit.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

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
}


def _params() -> list[Any]:
    out = []
    for stem, src, exp in FIXTURES:
        for engine in ("texmine",):
            marks = []
            reason = XFAILS.get((engine, stem))
            if reason:
                marks.append(pytest.mark.xfail(strict=True, reason=reason))
            out.append(pytest.param(engine, stem, src, exp, id=f"{engine}::{stem}", marks=marks))
    return out


@pytest.mark.parametrize(("engine", "stem", "src", "exp"), _params())
def test_adversarial_fixture(engine: str, stem: str, src: Path, exp: Path) -> None:
    expect = json.loads(exp.read_text(encoding="utf-8"))
    res = _run_texmine(src)
    _assert_expectations(res, expect)
