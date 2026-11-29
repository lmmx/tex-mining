"""Postrender invariant, end to end through Node KaTeX (render-texmine done_when).

A page of pre-rendered KaTeX elements is annotated by ``render`` (which re-renders each glossed
element with Node KaTeX). The output is re-scanned as HTML; stripping texmine's annotations from
every recovered TeX must return the source TeX exactly, span for span, and the prose between the
KaTeX elements must be untouched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from texmine import catalog, document, render
from texmine.verify import _node, js_dir

SOURCES = [
    ("inline", r"\pi_{\min} = \min_x \pi(x)"),
    ("inline", r"x_i^2 + \alpha"),
    ("display", r"\sum_{u \sim v} \pi(u) P(u, v) \{ f(u) - f(v) \}^2 \le \frac{1}{\lambda_2} \mathcal{E}(f, f)"),
    ("display", r"\begin{aligned} a &= b + 1 \\ c &< d \end{aligned}"),
    ("inline", r"t_{\mathrm{mix}}(\varepsilon) \le \log\frac{1}{\varepsilon \pi_{\min}}"),
]


def _page() -> str:
    rendered = _node("katex_check.mjs", [{"id": str(i), "tex": t, "display": k == "display"}
                                          for i, (k, t) in enumerate(SOURCES)])
    assert all(r["ok"] for r in rendered), rendered
    parts = ["<!doctype html><html><body>\n<h1>Mixing</h1>\n"]
    for i, r in enumerate(rendered):
        parts.append(f"<p>Prose before {i} &amp; a&lt;b.</p>\n{r['html']}\n")
    parts.append("<p>Tail.</p>\n</body></html>\n")
    return "".join(parts)


@pytest.mark.skipif(js_dir() is None, reason="Node + KaTeX not installed (texmine setup-js)")
def test_postrender_rescan_recovers_source_tex(tmp_path: Path) -> None:
    page = tmp_path / "page.html"
    page.write_text(_page(), encoding="utf-8")
    wd = tmp_path / "wd"
    cat, _ = catalog.scan(str(page), out_dir=str(wd))
    assert [s["delim"] for s in cat["spans"]] == ["katex"] * len(SOURCES)
    assert [s["tex"] for s in cat["spans"]] == [t for _, t in SOURCES]

    fams = sorted({o["family"] for o in cat["occurrences"].values()})
    assert len(fams) >= 6
    gl = {"families": {f: {"senses": [{"gloss": f"gloss of {f}", "intent": "test", "scope": "all"}]}
                       for f in fams},
          "equations": {cat["spans"][2]["id"]: {"gloss": "Poincaré inequality", "subexpressions": {}}},
          "subexprs": {}}
    (wd / "glossary.json").write_text(json.dumps(gl), encoding="utf-8")

    out = tmp_path / "page.annotated.html"
    res = render.render(str(page), str(wd), out=str(out), prerender=False)
    # every element was re-rendered with annotations (none silently left untouched)
    assert res["wrapped"] > 0
    assert len(res["payload"]["o"]) == res["wrapped"]
    text = out.read_text(encoding="utf-8")
    assert text.count("data-tm-o") >= res["wrapped"]
    # display elements keep exactly one katex-display wrapper, as in the source page
    assert text.count('class="katex-display"') == page.read_text(encoding="utf-8").count('class="katex-display"')
    assert '<span class="katex-display"><span class="katex-display">' not in text

    rescan = document.load(str(out), fmt="html")
    katex_spans = [s for s in rescan.spans if s.delim == "katex"]
    assert len(katex_spans) == len(SOURCES)
    annotated = [s.tex for s in katex_spans]
    assert all(a != t for a, (_, t) in zip(annotated, SOURCES, strict=True)), "an element was not annotated"
    assert [render.strip_annotations(a) for a in annotated] == [t for _, t in SOURCES]
    assert [s.kind for s in katex_spans] == [k for k, _ in SOURCES]

    # outside the KaTeX elements (and the appended data block) the page is byte-identical
    def prose(doc_text: str, spans) -> list[str]:
        cuts, pos = [], 0
        for s in spans:
            cuts.append(doc_text[pos:s.start])
            pos = s.end
        return cuts

    src_doc = document.load(str(page), fmt="html")
    assert prose(rescan.source, katex_spans) == prose(src_doc.source, src_doc.spans)
