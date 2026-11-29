"""User macros resolve for symbol identity only: the source is never rewritten."""

import json
import os

import pytest

from texmine import catalog, document
from texmine.macros import Macro, define, from_definition, load_site
from texmine.plan import _wants_equation_gloss
from texmine.render import annotate_tex, strip_annotations
from texmine.symbols import mine
from texmine.texparse import definitions, parse

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "macros")


def _fams(tex: str, macros: dict | None = None) -> dict[str, list[str | None]]:
    tree = parse(tex, macros)
    local = dict(macros or {})
    for m in definitions(tree):
        define(local, m)
    occs, _ = mine("s1", tex, tree, [0], [0], local)
    out: dict[str, list[str | None]] = {}
    for o in occs:
        out.setdefault(o.family, []).append(o.macro)
    return out


def test_zero_ary_macro_shares_family_with_its_expansion():
    m = {"\\R": Macro("\\R", 0, "\\mathbb{R}")}
    f = _fams(r"x \in \R, y \in \mathbb{R}", m)
    assert f["\\mathbb{R}"] == ["\\R", None]
    assert "\\R" not in f


def test_argument_macro_parses_its_argument_as_math():
    m = {"\\abs": Macro("\\abs", 1, "\\left|#1\\right|")}
    tree = parse(r"\abs{x} + \abs y", m)
    cmds = [c for c in tree.children if c.kind == "cmd"]
    assert [c.name for c in cmds] == ["\\abs", "\\abs"]
    f = _fams(r"\abs{x} + \abs y", m)
    assert f["x"] == [None] and f["y"] == [None]  # opaque wrapper: its arguments are ordinary symbols


def test_argument_braces_are_stripped_like_tex():
    m = {"\\vect": Macro("\\vect", 1, "\\mathbf{#1}")}
    f = _fams(r"\vect{v} = \mathbf{v} + \vect w", m)
    assert f["\\mathbf{v}"] == ["\\vect", None]
    assert f["\\mathbf{w}"] == ["\\vect"]


def test_optional_argument_default():
    defs = definitions(parse(r"\newcommand{\pd}[2][t]{\partial_{#1} #2}"))
    assert defs[0].nargs == 2 and defs[0].default == "t"
    tree = parse(r"\pd{u} + \pd[x]{u}", {d.name: d for d in defs})
    assert [c.opt is not None for c in tree.children if c.kind == "cmd"] == [False, True]


def test_definition_forms():
    tree = parse(r"\newcommand*{\R}{\mathbb R}\renewcommand\C{\mathbb{C}}\DeclareMathOperator*{\argmax}{arg\,max}"
                 r"\def\pair#1#2{\langle #1,#2\rangle}\let\eps=\varepsilon\gdef\N{\mathbb{N}}")
    d = {m.name: m for m in definitions(tree)}
    assert d["\\R"].body == "\\mathbb R" and d["\\C"].nargs == 0
    assert d["\\argmax"].body == "\\operatorname*{arg\\,max}"
    assert d["\\pair"].nargs == 2 and d["\\pair"].supported
    assert d["\\eps"].body == "\\varepsilon" and d["\\N"].body == "\\mathbb{N}"
    assert _fams(r"\eps + \R", d) == {"\\varepsilon": ["\\eps"], "+": [None], "\\mathbb{R}": ["\\R"]}


def test_nothing_inside_a_definition_is_mined():
    f = _fams(r"\newcommand{\Lag}{\mathcal{L}} \def\foo#1{x_{#1}}")
    assert f == {}


def test_delimited_def_is_left_opaque():
    m = from_definition("\\def", "\\foo", "#1.", "x_{#1}")
    assert m is not None and not m.supported
    assert "x" not in _fams(r"\def\foo#1.{x_{#1}} \foo 3.")


def test_self_referential_macro_terminates():
    f = _fams(r"\def\a{\a} \def\b{\c} \def\c{\b} \a + \b")
    assert "\\a" not in f and "\\b" not in f


def test_script_expansion_names_the_base_family():
    m = {"\\R": Macro("\\R", 0, "\\mathbb{R}"), "\\Rn": Macro("\\Rn", 0, "\\R^n")}
    f = _fams(r"x \in \Rn, \R^2", m)
    assert f["\\mathbb{R}"] == ["\\Rn", "\\R"]


def test_in_span_definition_then_use():
    f = _fams(r"\newcommand{\abs}[1]{|#1|} \abs{z}")
    assert f["z"] == [None]


@pytest.mark.parametrize("tex", [r"\abs{x} + \abs y", r"x \in \R^n", r"\vect{v}_i", r"\newcommand{\R}{\mathbb{R}} \R"])
def test_annotation_stays_insertion_only(tex):
    m = {"\\R": Macro("\\R", 0, "\\mathbb{R}"), "\\abs": Macro("\\abs", 1, "\\left|#1\\right|"),
         "\\vect": Macro("\\vect", 1, "\\mathbf{#1}")}
    tree = parse(tex, m)
    o, x = mine("s1", tex, tree, [0], [0], m)
    new, _ = annotate_tex(tex, [vars(q) for q in o], [vars(q) for q in x], "s1", eq_marker=True,
                          glossed_subs={q.id for q in x})
    parse(new, m)
    assert strip_annotations(new) == tex


def test_site_macros_json(tmp_path):
    site = load_site(os.path.join(FIX, "site-macros.katex.json"))
    assert site["\\ip"].nargs == 2 and site["\\RR"].origin == "site"
    assert load_site({"macros": {"\\X": "\\mathcal{X}"}})["\\X"].body == "\\mathcal{X}"  # whole KaTeX options
    doc = document.load(os.path.join(FIX, "site-macros.md"), macros=os.path.join(FIX, "site-macros.katex.json"))
    cat = catalog.build(doc)
    fams = cat["families"]
    assert fams["\\mathbb{R}"]["macros"] == ["\\RR"] and fams["\\mathbb{R}"]["count"] == 2
    assert fams["\\mathbb{E}"]["macros"] == ["\\EE"]
    assert {"x", "y", "X"} <= set(fams)
    assert not {"\\RR", "\\EE", "\\norm", "\\ip"} & set(fams)
    assert cat["macros"]["\\norm"]["defined_in"] == "site"
    # without the site config the same page is opaque: the macros are what make identity right
    bare = catalog.build(document.load(os.path.join(FIX, "site-macros.md")))
    assert bare["families"]["\\mathbb{R}"]["count"] == 1


def test_document_macro_table_and_preamble_span():
    path = os.path.join(os.path.dirname(__file__), "fixtures", "adversarial", "018-document-macros.md")
    cat = catalog.build(document.load(path))
    pre = cat["spans"][0]
    assert pre["defines_only"] and "\\R" in pre["defines"]
    assert not _wants_equation_gloss(pre)
    assert cat["macros"]["\\R"]["defined_in"] == pre["id"]
    assert cat["families"]["\\mathbb{R}"]["macros"] == ["\\R"]


def test_cli_scan_accepts_site_macros(tmp_path):
    from texmine.cli import main
    wd = tmp_path / "wd"
    assert main(["scan", os.path.join(FIX, "site-macros.md"), "--workdir", str(wd),
                 "--macros", os.path.join(FIX, "site-macros.katex.json")]) == 0
    cat = json.loads((wd / "catalog.json").read_text(encoding="utf-8"))
    assert cat["families"]["\\mathbb{R}"]["macros"] == ["\\RR"]


def test_catalog_is_independent_of_hash_seed():
    """Set iteration order varies with PYTHONHASHSEED; the catalogue (and so prompts) must not."""
    import subprocess
    import sys
    code = ("import json,sys; from texmine import catalog, document; "
            "c = catalog.build(document.load(sys.argv[1])); print(json.dumps(c, sort_keys=True))")
    path = os.path.join(os.path.dirname(__file__), "..", "examples", "random-walks", "random-walks.md")
    src = os.path.join(os.path.dirname(__file__), "..", "src")
    outs = {subprocess.run([sys.executable, "-c", code, path], capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": src}).stdout
            for seed in ("0", "1", "2")}
    assert len(outs) == 1


def test_katex_builtin_aliases_resolve_without_any_config():
    f = _fams(r"x \in \R, y \in \mathbb{R}, \infin, a \rarr b")
    assert f["\\mathbb{R}"] == ["\\R", None]
    assert f["\\infty"] == ["\\infin"] and f["\\rightarrow"] == ["\\rarr"]
    assert "\\R" not in f and "\\infin" not in f


def test_site_and_document_macros_override_katex_builtins():
    assert _fams(r"\R", {"\\R": Macro("\\R", 0, "\\mathcal{R}")}) == {"\\mathcal{R}": ["\\R"]}
    assert _fams(r"\renewcommand{\R}{\mathcal{R}} x \in \R")["\\mathcal{R}"] == ["\\R"]


def test_katex_builtin_table_neither_shadows_builtins_nor_drifts_from_katex():
    import re

    from texmine import builtin
    from texmine.macros import KATEX_BUILTINS
    from texmine.verify import js_dir

    for name, body in KATEX_BUILTINS.items():
        assert not builtin.lookup(name), name  # never re-family a symbol texmine already knows
        assert body.count("#") == 0, name  # 0-ary: the parser's arity is unaffected
    d = js_dir()
    src = os.path.join(d, "node_modules", "katex", "src", "macros.js") if d else ""
    if not os.path.exists(src):
        pytest.skip("KaTeX source not installed (texmine setup-js)")
    with open(src, encoding="utf-8") as fh:
        katex = {a.replace("\\\\", "\\"): b.replace("\\\\", "\\")
                 for a, b in re.findall(r'defineMacro\("(\\\\[A-Za-z]+)",\s*"([^"]*)"\)', fh.read())}
    assert {k: katex.get(k) for k in KATEX_BUILTINS} == KATEX_BUILTINS


def test_providecommand_never_replaces_an_existing_name():
    # KaTeX 0.16.22 renders all four as the comment says (checked by rendering, latex-macros review)
    assert _fams(r"\providecommand{\R}{\mathcal{R}} x \in \R")["\\mathbb{R}"] == ["\\R"]  # KaTeX's alias wins
    assert _fams(r"\newcommand{\Q}{\mathbb{Q}}\providecommand{\Q}{\mathcal{Q}} \Q") == {"\\mathbb{Q}": ["\\Q"]}
    assert _fams(r"\providecommand{\alpha}{\mathcal{A}} \alpha") == {"\\alpha": [None]}  # a primitive
    assert _fams(r"\providecommand{\Q}{\mathcal{Q}} \Q") == {"\\mathcal{Q}": ["\\Q"]}  # fresh: defined
    site = {"\\R": Macro("\\R", 0, "\\mathcal{R}", origin="site")}
    assert _fams(r"\providecommand{\R}{\mathbb{R}} \R", site) == {"\\mathcal{R}": ["\\R"]}  # site config first
    # the parser agrees: a skipped \providecommand does not change the arity of what it shadows
    t = {"\\abs": Macro("\\abs", 1, "\\left|#1\\right|")}
    assert _fams(r"\providecommand{\abs}{A} \abs{x}", t) == {"x": [None]}


def test_catalog_lists_only_definitions_that_took(tmp_path):
    p = tmp_path / "p.md"
    p.write_text("Let $\\providecommand{\\R}{\\mathcal{R}}\\providecommand{\\Q}{\\mathbb{Q}}$ and $x \\in \\R, q \\in \\Q$.\n")
    cat = catalog.build(document.load(str(p)))
    assert cat["spans"][0]["defines"] == ["\\Q"] and cat["spans"][0]["defines_only"]
    assert cat["macros"]["\\Q"]["provide"] is True and "\\R" not in cat["macros"]
    assert cat["families"]["\\mathbb{R}"]["macros"] == ["\\R"] and "\\mathcal{R}" not in cat["families"]
