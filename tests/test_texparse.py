import pytest

from texmine.texparse import TexParseError, canon, parse, walk


@pytest.mark.parametrize(
    "src, expected",
    [
        (r"x_i^2", r"x_{i}^{2}"),
        (r"x _ { i }", r"x_{i}"),
        (r"x^2_i", r"x_{i}^{2}"),
        (r"\mathrm{S}_1", r"\mathrm{S}_{1}"),
        (r"p^{(t)}_{i,j}", r"p_{i,j}^{(t)}"),
        (r"\frac{a}{b}", r"\frac{a}{b}"),
        (r"\frac ab", r"\frac{a}{b}"),
        (r"\sqrt[3]{x}", r"\sqrt[3]{x}"),
        (r"\left( a \right)", r"\left(a\right)"),
        (r"\Big( x \Big)", r"\Big(x\Big)"),
        (r"x''", r"x''"),
        (r"\operatorname{grad} u", r"\operatorname{grad}u"),
        (r"\alpha x", r"\alpha x"),
        (r"\text{if } x", r"\text{if}x"),
    ],
)
def test_canon(src, expected):
    assert canon(parse(src)) == expected


@pytest.mark.parametrize("src", [r"{x", r"x}", r"\left( x", r"\begin{a} x \end{b}", "x_1_2", "x^1^2", "\\"])
def test_errors(src):
    with pytest.raises(TexParseError):
        parse(src)


def test_offsets_cover_source():
    src = r"\mathcal{A}_{k+1} = \dfrac{n}{2} + \hat\theta'"
    tree = parse(src)
    for node, _ in walk(tree):
        assert 0 <= node.start <= node.end <= len(src)
    top = [c for c in tree.children if c.kind != "space"]
    assert src[top[0].start:top[0].end] == r"\mathcal{A}_{k+1}"
    assert src[top[-1].start:top[-1].end] == r"\hat\theta'"


def test_env_and_align():
    tree = parse(r"\begin{aligned} a &= b \\ c &= d \end{aligned}")
    env = tree.children[0]
    assert env.kind == "env" and env.name == "aligned"


def test_text_is_opaque():
    tree = parse(r"\text{where $x$ is } y")
    cmd = tree.children[0]
    assert cmd.kind == "cmd" and cmd.args[0].name == "raw"
