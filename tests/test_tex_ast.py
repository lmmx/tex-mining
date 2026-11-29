from __future__ import annotations

from tex_mining.tex_ast import (
    ast_stats,
    extract_subexpression_spans,
    normalize_tex_symbol,
    parse_tex_math,
    strip_katex_html_wrappers,
)


def test_ast_preserves_offsets_and_decomposes_relation() -> None:
    tex = r"(T\mu)_j := \sum_{i=1}^{n} \mu_i P_{ij}"
    root = parse_tex_math(tex)
    count, depth, complexity = ast_stats(root)
    assert count >= 8
    assert depth >= 2
    assert complexity > 8.0

    spans = extract_subexpression_spans("eq_0001", tex, root)
    kinds = [s["kind"] for s in spans]
    assert kinds[0] == "equation"
    assert "lhs" in kinds and "rhs" in kinds
    for sp in spans:
        assert tex[int(sp["start"]) : int(sp["end"])] == sp["tex"]


def test_ast_splits_align_rows() -> None:
    tex = r"\begin{align} \pi T &= \pi \\ \sum_{i=1}^{n} \pi_i &= 1 \end{align}"
    root = parse_tex_math(tex)
    spans = extract_subexpression_spans("eq_0002", tex, root)
    rows = [s for s in spans if s["kind"] == "row"]
    assert len(rows) == 2


def test_strip_katex_html_wrappers_is_idempotent() -> None:
    wrapped = r"\htmlData{tex-sym=sym_alpha_1234}{\alpha} + \htmlData{tex-sym=sym_x_0_abcd}{x_{0}}"
    unwrapped = strip_katex_html_wrappers(wrapped)
    assert unwrapped == r"\alpha + x_{0}"
    assert strip_katex_html_wrappers(unwrapped) == unwrapped


def test_normalize_tex_symbol_canonicalizes_spacing_and_braces() -> None:
    assert normalize_tex_symbol(r"x_{ 0 }") == "x_0"
    assert normalize_tex_symbol(r"\mathcal{ X }") == r"\mathcal{X}"
    assert normalize_tex_symbol(r"P_{ i j }") == r"P_{i j}"
