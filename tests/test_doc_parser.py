from __future__ import annotations

from pathlib import Path

from tex_mining.doc_parser import parse_document

FIXTURE = Path(__file__).parent / "fixtures" / "sample_markov.md"


def test_markdown_ignores_frontmatter_code_and_currency() -> None:
    text = FIXTURE.read_text(encoding="utf-8")
    parsed = parse_document(text, source_path=str(FIXTURE))

    raw_tex_list = [m.raw_tex for m in parsed.math_spans]
    # Must NOT capture currency or bash code or inline code
    assert all("PRICE" not in t and "HOME" not in t for t in raw_tex_list)
    assert all("5 to " not in t and "20" not in t for t in raw_tex_list)
    assert any("\\mathcal{X}" in t for t in raw_tex_list)
    assert any("\\begin{align}" in t for t in raw_tex_list)
    assert sum(1 for m in parsed.math_spans if m.display) == 3

    # Exact offset round-trip verification
    for m in parsed.math_spans:
        assert text[m.inner_start : m.inner_end] == m.raw_tex


def test_markdown_currency_edge_cases() -> None:
    md = "Costs $5-$10 or ($5-$10), escaped \\$x\\$, real math ($a + b$), and $c$."
    parsed = parse_document(md, source_path="currency.md")
    assert [m.raw_tex for m in parsed.math_spans] == ["a + b", "c"]


def test_html_katex_annotation_extraction() -> None:
    html_doc = """
    <html><body>
      <h1>Model</h1>
      <p>Let <span class="katex"><math><semantics><annotation encoding="application/x-tex">\\alpha + \\beta</annotation></semantics></math></span> be given.</p>
      <pre>$not_math$</pre>
      <div class="katex-display"><span class="katex"><math><semantics><annotation encoding="application/x-tex">E = mc^2</annotation></semantics></math></span></div>
    </body></html>
    """
    parsed = parse_document(html_doc, source_path="doc.html")
    assert len(parsed.math_spans) == 2
    assert parsed.math_spans[0].raw_tex == "\\alpha + \\beta"
    assert parsed.math_spans[0].display is False
    assert parsed.math_spans[1].raw_tex == "E = mc^2"
    assert parsed.math_spans[1].display is True


def test_latex_preamble_macros_and_comments() -> None:
    tex_doc = r"""
    \documentclass{article}
    \newcommand{\E}{\mathbb{E}}
    \DeclareMathOperator{\Tr}{Tr}
    \begin{document}
    \section{Setup}
    % Ignore commented math $z = 99$
    Let $\E[X]$ have trace $\Tr(A)$.
    \begin{equation}
      \E[X] = \Tr(A)
    \end{equation}
    \end{document}
    """
    parsed = parse_document(tex_doc, source_path="paper.tex")
    assert parsed.macros["\\E"] == "\\mathbb{E}"
    assert parsed.macros["\\Tr"] == "\\operatorname{Tr}"
    assert all("99" not in m.raw_tex for m in parsed.math_spans)
    assert len(parsed.math_spans) == 3
    assert parsed.math_spans[-1].display is True
