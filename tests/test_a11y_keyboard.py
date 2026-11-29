"""Keyboard model, as the accessibility tree exposes it (render-texmine, screen-reader thread).

A postrendered page is loaded in Chromium (Playwright, offline) and walked with Tab and the arrow
keys; ``js/a11y_probe.cjs`` reports the roles, names, descriptions and live-region text at each
step. This is not a screen-reader run: it checks what a screen reader would be *given*. The faults
it pins were predicted by static review and confirmed in the tree on 2026-11-29: focusable
containers with no role (``generic``, where ARIA prohibits naming), 39 of 50 focus stops on the
worked example with no name at all, an interactive ``role="tooltip"``, and a stale tooltip left
pinned when focus moved to an unglossed equation.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_postrender_invariant import SOURCES, _page

from texmine import catalog, render
from texmine.verify import js_dir

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "js" / "a11y_probe.cjs"


def _node_env() -> dict | None:
    node = shutil.which("node")
    npm = shutil.which("npm")
    if not node:
        return None
    env = dict(os.environ)
    if npm:
        root = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip()
        env["NODE_PATH"] = os.pathsep.join(p for p in (env.get("NODE_PATH"), root) if p)
    ok = subprocess.run([node, "-e", "require('playwright')"], env=env, capture_output=True)
    return env if ok.returncode == 0 else None


ENV = _node_env() if js_dir() is not None else None


@pytest.mark.skipif(ENV is None, reason="needs Node + KaTeX (texmine setup-js) and Node Playwright with Chromium")
def test_keyboard_model_accessibility_tree(tmp_path: Path) -> None:
    page = tmp_path / "page.html"
    page.write_text(_page(), encoding="utf-8")
    wd = tmp_path / "wd"
    cat, _ = catalog.scan(str(page), out_dir=str(wd))
    fams = sorted({o["family"] for o in cat["occurrences"].values()})
    glossed_eq = cat["spans"][2]["id"]
    gl = {"families": {f: {"senses": [{"gloss": f"gloss of family {i}", "intent": "test", "scope": "all"}]}
                       for i, f in enumerate(fams)},
          "equations": {glossed_eq: {"gloss": "Poincare inequality", "subexpressions": {}}},
          "subexprs": {}}
    (wd / "glossary.json").write_text(json.dumps(gl), encoding="utf-8")
    out = tmp_path / "page.annotated.html"
    render.render(str(page), str(wd), out=str(out))  # default: symbol heads prerendered

    r = subprocess.run(["node", str(PROBE), str(out), str(len(SOURCES))], env=ENV,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["errors"] == []

    # every focus stop is a named group (never an unnamed or named generic)
    assert d["focusables"] and len(d["focusables"]) == len(SOURCES)
    assert all(f["role"] == "group" and f["label"] for f in d["focusables"]), d["focusables"]
    for s in d["stops"]:
        assert s["focused"]["role"] == "group" and s["focused"]["name"], s["focused"]

    # the popup holds buttons, so it is not a tooltip and not itself a live region;
    # announcements go through a separate status region
    assert d["tip"]["role"] != "tooltip"
    assert "live" not in d["tip"]["props"]
    assert d["status"]["role"] == "status"

    # arrow keys inside an equation announce the symbol's gloss as plain text (no TeX source)
    for s in d["stops"]:
        right = s["keys"][0]["state"]
        assert "gloss of" in right["live"], right
        assert "\\" not in right["live"], right
        assert right["describedby"] == "tm-tip"

    # moving focus never leaves another equation's tooltip showing
    for s in d["stops"]:
        st = s["state"]
        assert st["tipHidden"] or st["tipInFocused"], st
        assert st["describedby"] in (None, "tm-tip")
    glossed = [s for s in d["stops"] if s["focused"]["name"].startswith("Equation. Poincare")]
    assert len(glossed) == 1
    # an equation's own gloss is its name; it is not repeated as the description
    assert glossed[0]["state"]["describedby"] is None and glossed[0]["focused"]["description"] == ""

    assert d["afterEscape"]["tipHidden"] and d["afterEscape"]["describedby"] is None
