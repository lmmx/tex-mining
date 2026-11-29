"""End-to-end texmine pipeline on a small synthetic document, with hand-written results."""

import json
import os
import re
import shutil

import pytest

from texmine.catalog import scan
from texmine.merge import merge
from texmine.plan import plan, render_prompt
from texmine.render import annotate_tex, fill_template, render, strip_annotations
from texmine.symbols import mine
from texmine.texparse import parse

DOC = r"""---
title: Tiny
---

## Setup

Let $G = (V, E)$ be a graph and let $p^{(t)}_{uv}$ denote the probability of going from $u$ to $v$ in $t$ steps.

$$
\pi P = \pi
$$

where $\pi$ is the stationary distribution and $P$ the transition matrix. Note $\frac ab$ and $x_i^2$.
"""


@pytest.fixture()
def wd(tmp_path):
    p = tmp_path / "tiny.md"
    p.write_text(DOC)
    cat, wd = scan(str(p))
    return str(p), wd, cat


def _write(wd, jid, obj):
    with open(os.path.join(wd, "results", f"{jid}.json"), "w") as fh:
        json.dump(obj, fh)


def test_plan_is_deterministic(wd, tmp_path):
    path, w, cat = wd
    j1 = [(j["id"], j["hash"]) for j in plan(cat, w)]
    j2 = [(j["id"], j["hash"]) for j in plan(cat, w)]
    assert j1 == j2 and j1


def test_merge_validates_and_render_roundtrips(wd):
    path, w, cat = wd
    jobs = plan(cat, w, stages=(1,))
    items = []
    for j in jobs:
        out = {"job": j["id"], "items": []}
        for it in j["items"]:
            sense = {"gloss": f"gloss of {it['key']}", "intent": "matters", "scope": "all", "defined_at": None}
            if it["key"] == "p":
                sense["template"] = "probability from {sub.0} to {sub.1} in {sup.0} steps"
            out["items"].append({"key": it["key"], "senses": [sense], "confidence": "high"})
            items.append(it["key"])
        _write(w, j["id"], out)
    gl, rep = merge(cat, w)
    assert rep.ok(), rep.errors
    assert "p" in gl["families"]
    # stage 2
    jobs2 = plan(cat, w, stages=(2,))
    assert jobs2, "display equation should get a stage-2 job"
    prompt = render_prompt(cat, jobs2[0], gl)
    assert "symbol_glosses" in prompt
    for j in jobs2:
        _write(w, j["id"], {"job": j["id"], "items": [{"span": it["span"], "gloss": "says something",
                                                       "intent": "why", "subexpressions": {}} for it in j["items"]]})
    gl, rep = merge(cat, w)
    assert rep.ok(), rep.errors
    r = render(path, w, out=path + ".out.md", display=("tooltip", "legend"))
    text = r["text"]
    assert "\\htmlData{tm-o=" in text and "\\htmlData{tm-e=" in text
    assert strip_annotations(text).rstrip("\n") == DOC.rstrip("\n")
    payload = r["payload"]
    filled = [o[2] for o in payload["o"].values() if o[3].startswith("p_")]
    assert filled == ["probability from $u$ to $v$ in $t$ steps"]


def test_merge_rejects_bad_results(wd):
    path, w, cat = wd
    jobs = plan(cat, w, stages=(1,))
    j = jobs[0]
    bad = {"job": j["id"], "items": [{"key": "nope", "senses": []},
                                     {"key": j["items"][0]["key"], "senses": [{"gloss": "x" * 500, "intent": "$\\frac{$"}]}]}
    _write(w, j["id"], bad)
    gl, rep = merge(cat, w)
    fields = {(e["item"], e["field"].split("[")[0]) for e in rep.errors}
    assert ("nope", "key") in fields
    assert any(f[1] == "senses" for f in fields)
    assert j["items"][0]["key"] not in gl["families"]  # invalid item not merged


def test_bare_args_are_braced():
    tex = r"\frac ab + x_i^2"
    o, x = mine("s1", tex, parse(tex), [0], [0])
    new, wrapped = annotate_tex(tex, [vars(q) for q in o], [], "s1", eq_marker=True, glossed_subs=set())
    assert new.startswith(r"\htmlData{tm-e=s1}{}\frac {\htmlData{tm-o=")
    assert re.search(r"\\htmlData\{tm-o=o\d+\}\{x_i\^2\}", new)
    assert strip_annotations(new) == tex
    parse(new)  # still valid TeX for our parser


def test_alignment_never_crossed():
    tex = r"\begin{aligned} a &= (b, c) \\ d &= e \end{aligned}"
    o, x = mine("s1", tex, parse(tex), [0], [0])
    new, _ = annotate_tex(tex, [vars(q) for q in o], [vars(q) for q in x], "s1", eq_marker=False,
                          glossed_subs={q.id for q in x})
    parse(new)
    assert strip_annotations(new) == tex


def test_fill_template_missing_slot():
    assert fill_template("from {sub.0} to {sub.1}", {"sub_parts": ["u"]}) is None
    assert fill_template("at {sup}", {"sup": "(t+1)"}) == "at $t+1$"


@pytest.mark.skipif(not shutil.which("node") or not os.path.isdir(
    os.path.join(os.path.dirname(__file__), "..", "js", "node_modules", "katex")), reason="needs node + katex")
def test_verify_katex(wd):
    from texmine.verify import verify
    path, w, cat = wd
    test_merge_validates_and_render_roundtrips(wd)
    assert verify(path, w, annotated=path + ".out.md", pixels=False) == 0


def test_strip_does_not_eat_escaped_brace():
    tex = r"\text{if } \{u, v\} \in E"
    o, x = mine("s1", tex, parse(tex), [0], [0])
    new, _ = annotate_tex(tex, [vars(q) for q in o], [vars(q) for q in x], "s1", eq_marker=True,
                          glossed_subs={q.id for q in x})
    assert strip_annotations(new) == tex


@pytest.mark.parametrize("tex", [r"\dfrac{1}{d(u)}", r"\frac{a}{b}", r"\frac ab", r"{x}_i + \{y\}", r"\sqrt x^2"])
def test_strip_roundtrip_group_shapes(tex):
    o, x = mine("s1", tex, parse(tex), [0], [0])
    new, _ = annotate_tex(tex, [vars(q) for q in o], [vars(q) for q in x], "s1", eq_marker=True,
                          glossed_subs={q.id for q in x})
    parse(new)
    assert strip_annotations(new) == tex


def test_asides_triage_draft_render_roundtrip(wd):
    path, w, cat = wd
    jobs = plan(cat, w, stages=(3,))
    t = next(j for j in jobs if j["kind"] == "triage")
    pick = t["items"][0]["anchor"]
    _write(w, "T001", {"job": "T001", "selected": [
        {"anchor": pick, "kind": "intuition", "placement": "margin", "focus": "say why"},
        {"anchor": "nope", "kind": "intuition", "placement": "margin", "focus": "x"}]})
    gl, rep = merge(cat, w)
    assert any(e["item"] == "nope" for e in rep.errors)
    assert [s["anchor"] for s in gl["triage"]["selected"]] == [pick]
    _write(w, "T001", {"job": "T001", "selected": [
        {"anchor": pick, "kind": "intuition", "placement": "margin", "focus": "say why"}]})
    gl, rep = merge(cat, w)
    assert rep.ok(), rep.errors
    jobs = plan(cat, w, stages=(4,))
    d = next(j for j in jobs if j["kind"] == "aside")
    assert plan(cat, w, stages=(4,)) and os.path.exists(os.path.join(w, "jobs", "T001.json"))  # stage 3 kept
    para = d["items"][0]["paragraph"]
    words = [x for x in para.split() if "$" not in x][:3]
    _write(w, d["id"], {"job": d["id"], "kind": "intuition", "title": "Why", "body": "Because $x$ is.",
                        "anchor_text": " ".join(words) if para.count(" ".join(words)) == 1 else ""})
    gl, rep = merge(cat, w)
    assert rep.ok(), rep.errors
    assert gl["asides"]
    r = render(path, w, out=path + ".a.md", display=("tooltip", "asides"))
    assert "<aside class=\"tm-aside" in r["text"]
    assert strip_annotations(r["text"]).rstrip("\n") == DOC.rstrip("\n")


def test_aside_anchor_must_be_unique(wd):
    path, w, cat = wd
    from texmine.asides import validate_aside
    from texmine.merge import Report, _check_tex
    job = {"id": "D001", "items": [{"anchor": "anc", "block": cat["spans"][0]["block"], "kind": "recall",
                                    "placement": "margin"}]}
    rep = Report()
    assert validate_aside(cat, job, {"body": "ok", "anchor_text": "zebra crossing"}, rep, _check_tex) is None
    assert any(e["field"] == "anchor_text" for e in rep.errors)


def test_aside_admonition_style_roundtrips(wd):
    path, w, cat = wd
    from texmine.plan import load_glossary
    gl = load_glossary(w)
    b = cat["spans"][0]["block"]
    gl["asides"] = {"anc_x": {"anchor": "anc_x", "block": b, "kind": "caveat", "placement": "margin",
                              "title": "Mind the letter", "body": "Here $p$ is a probability.", "anchor_text": ""}}
    with open(os.path.join(w, "glossary.json"), "w") as fh:
        json.dump(gl, fh)
    r = render(path, w, out=path + ".adm.md", display=("asides",), aside_style="markdown-admonition")
    assert "> [!WARNING] Mind the letter" in r["text"]
    assert strip_annotations(r["text"]).rstrip("\n") == DOC.rstrip("\n")
