"""Annotation quality as a regression test: the committed worked example must pass its gold set,
and the gold set must catch plausible corruptions (so it measures meaning, not formatting)."""

import copy
import json
import os

from texmine.evaluate import evaluate

EX = os.path.join(os.path.dirname(__file__), "..", "examples", "random-walks")
WD = os.path.join(EX, ".texmine", "random-walks")


def _load():
    with open(os.path.join(EX, "random-walks.md"), encoding="utf-8") as fh:
        src = fh.read()
    load = lambda n: json.load(open(os.path.join(WD, n), encoding="utf-8"))  # noqa: E731
    gold = json.load(open(os.path.join(EX, "gold.json"), encoding="utf-8"))
    return src, load("catalog.json"), load("glossary.json"), gold


def test_worked_example_passes_gold():
    src, cat, gl, gold = _load()
    rep = evaluate(src, cat, gl, gold)
    assert rep["gold"]["failed"] == 0, rep["gold"]["failures"]
    assert rep["coverage"] == 1.0
    assert rep["grounding_mean"] >= 0.6  # a proxy floor; the least-grounded list is for review


def test_gold_catches_swapped_glosses():
    src, cat, gl, gold = _load()
    bad = copy.deepcopy(gl)
    f = bad["families"]
    f["E"]["senses"], f["\\mathcal{E}"]["senses"] = f["\\mathcal{E}"]["senses"], f["E"]["senses"]
    rep = evaluate(src, cat, bad, gold)
    assert any("E:" in x for x in rep["gold"]["failures"])


def test_gold_catches_collapsed_overloading():
    src, cat, gl, gold = _load()
    bad = copy.deepcopy(gl)
    bad["families"]["n"]["senses"] = bad["families"]["n"]["senses"][:1]
    bad["families"]["n"]["senses"][0]["scope"] = "all"
    rep = evaluate(src, cat, bad, gold)
    assert any(x.startswith("n:") for x in rep["gold"]["failures"])


def test_gold_catches_missing_annotation():
    src, cat, gl, gold = _load()
    bad = copy.deepcopy(gl)
    del bad["families"]["\\gamma"]
    rep = evaluate(src, cat, bad, gold)
    assert rep["coverage"] < 1.0 and any("\\gamma" in x for x in rep["gold"]["failures"])


def test_gold_catches_senses_swapped_between_sections():
    src, cat, gl, gold = _load()
    bad = copy.deepcopy(gl)
    s = bad["families"]["n"]["senses"]
    s[0]["scope"], s[1]["scope"] = s[1]["scope"], s[0]["scope"]
    rep = evaluate(src, cat, bad, gold)
    assert any(x.startswith("n: the sense scoped") for x in rep["gold"]["failures"])


def test_correct_intent_does_not_rescue_a_wrong_gloss():
    src, cat, gl, gold = _load()
    for key, wrong in (("\\mathcal{E}", "the error term of the approximation"), ("\\gamma", "a path in the graph")):
        bad = copy.deepcopy(gl)
        for s in bad["families"][key]["senses"]:
            s["gloss"] = wrong  # intent left intact: it still names the right concept
        rep = evaluate(src, cat, bad, gold)
        assert any(x.startswith(f"{key}:") for x in rep["gold"]["failures"]), key


def test_must_stems_match_word_starts_not_interiors():
    src, cat, gl, gold = _load()
    for key, i, wrong in (("n", 0, "the inverted step length"), ("V", None, "a convertible bound")):
        bad = copy.deepcopy(gl)
        for j, s in enumerate(bad["families"][key]["senses"]):
            if i is None or i == j:
                s["gloss"] = wrong  # "vert" occurs only inside a word
        rep = evaluate(src, cat, bad, gold)
        assert any(x.startswith(f"{key}:") for x in rep["gold"]["failures"]), key
