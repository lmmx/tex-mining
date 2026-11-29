"""Tests for external --data-file sidecar, postrender strip invariant, marginalia rendering, and JS syntax."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from texmine import catalog, document, marginalia, render

EXAMPLE = Path(__file__).parent.parent / "examples" / "random-walks" / "random-walks.md"
JS_ASSET = Path(__file__).parent.parent / "src" / "texmine" / "assets" / "texmine.js"


def test_render_external_data_file_sidecar_and_strip_roundtrip(tmp_path: Path) -> None:
    src_file = tmp_path / "doc.md"
    src_file.write_text("# Demo\n\nLet $x$ be a state and $y = x + 1$.\n", encoding="utf-8")
    wd = tmp_path / "wd"
    cat, _ = catalog.scan(str(src_file), out_dir=str(wd))

    # Minimal glossary so render wraps x and y
    gl = {
        "families": {
            "x": {"senses": [{"gloss": "current state", "intent": "tracks system position", "scope": "all"}]},
            "y": {"senses": [{"gloss": "next state", "intent": "shifted state", "scope": "all"}]},
        },
        "equations": {},
        "subexprs": {},
    }
    (wd / "glossary.json").write_text(json.dumps(gl), encoding="utf-8")

    data_file = tmp_path / "out" / "texmine-data.json"
    out_md = tmp_path / "out" / "doc.annotated.md"
    res = render.render(
        str(src_file),
        str(wd),
        out=str(out_md),
        assets="link",
        assets_url="/assets",
        data_file=str(data_file),
        data_url="/assets/texmine-data.json",
        prerender=False,
    )

    assert data_file.exists()
    payload = json.loads(data_file.read_text(encoding="utf-8"))
    assert payload["o"] and payload["f"]
    assert '<script type="application/json" id="texmine-data">' not in res["text"]
    assert 'data-texmine-src="/assets/texmine-data.json"' in res["text"]
    assert render.strip_annotations(res["text"]) == src_file.read_text(encoding="utf-8")


def test_postrender_annotation_tex_strip_invariant() -> None:
    """Re-scanning rendered KaTeX HTML and stripping wrappers from each annotation TeX matches source."""
    raw_tex = r"\alpha + x_i^2"
    html_src = (
        '<html><body><p>'
        '<span class="katex"><span class="katex-mathml"><math><semantics>'
        f'<annotation encoding="application/x-tex">{raw_tex}</annotation>'
        '</semantics></math></span></span></p></body></html>'
    )
    doc = document.load("page.html", text=html_src, fmt="html")
    cat = catalog.build(doc)
    occs = list(cat["occurrences"].values())
    ann_tex, wrapped = render.annotate_tex(raw_tex, occs, [], "s1", eq_marker=True, glossed_subs=set())
    assert wrapped
    # Simulate postrender output where KaTeX places ann_tex into <annotation encoding="application/x-tex">
    post_html = html_src.replace(raw_tex, ann_tex)
    rescan = document.load("page.annotated.html", text=post_html, fmt="html")
    assert len(rescan.spans) == 1
    assert render.strip_annotations(rescan.spans[0].tex) == raw_tex


@pytest.mark.parametrize("style", ["aside-block", "tufte-html", "markdown-admonition"])
def test_marginalia_insertion_and_byte_for_byte_strip(style: str) -> None:
    doc = document.load(str(EXAMPLE))
    asides = [
        {
            "id": "a001",
            "block": 1,
            "type": "intuition",
            "title": "Why reversible chains matter",
            "body": "Detailed balance makes the transition matrix self-adjoint in the stationary inner product.",
            "placement": "collapsible",
        }
    ]
    out = marginalia.render_marginalia(doc, asides, style=style)
    assert "texmine:aside:begin id=a001" in out
    assert marginalia.strip_marginalia(out) == doc.source


def test_texmine_js_parses_cleanly_in_node() -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    r = subprocess.run(["node", "--check", str(JS_ASSET)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
