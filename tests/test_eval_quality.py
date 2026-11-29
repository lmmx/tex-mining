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


DENSE = os.path.join(os.path.dirname(__file__), "..", "examples", "dense")


def _load_dense(gold="gold.8c1626d2.json"):
    wd = os.path.join(DENSE, ".texmine", "sinkhorn-mirror")
    with open(os.path.join(DENSE, "sinkhorn-mirror.md"), encoding="utf-8") as fh:
        src = fh.read()
    load = lambda p: json.load(open(p, encoding="utf-8"))  # noqa: E731
    return (src, load(os.path.join(wd, "catalog.json")), load(os.path.join(wd, "glossary.json")),
            load(os.path.join(DENSE, gold)))


def test_dense_example_passes_both_independent_gold_sets():
    # two gold sets written in parallel by two instances, neither of them the annotator
    for name in ("gold.json", "gold.8c1626d2.json"):
        src, cat, gl, gold = _load_dense(name)
        rep = evaluate(src, cat, gl, gold)
        assert rep["gold"]["failed"] == 0, (name, rep["gold"]["failures"])
        assert rep["coverage"] == 1.0


def test_dense_gold_catches_swapped_overloads_and_imported_readings():
    src, cat, gl, gold = _load_dense()
    bad = copy.deepcopy(gl)
    s = bad["families"]["\\eta"]["senses"]
    s[0]["scope"], s[1]["scope"] = s[1]["scope"], s[0]["scope"]  # step size read in §4
    for x in bad["families"]["\\varepsilon"]["senses"]:
        x["gloss"] = "small tolerance for the stopping rule"  # random-walks' reading, imported
    for x in bad["families"]["L"]["senses"]:
        x["gloss"] = "the Lagrangian"  # L / \mathcal{L} font collision
    fails = evaluate(src, cat, bad, gold)["gold"]["failures"]
    for key in ("\\eta:", "\\varepsilon:", "L:"):
        assert any(f.startswith(key) for f in fails), (key, fails)


def test_vacuous_scope_section_is_not_a_disagreement_but_a_real_one_is():
    src, cat, gl, gold = _load_dense()
    bad = copy.deepcopy(gl)
    tau = bad["families"]["\\tau"]["senses"]
    tau[0]["scope"] = sorted(set(tau[0]["scope"]) | {0, 7})  # tau never occurs in §0 or §7
    assert evaluate(src, cat, bad, gold)["gold"]["failed"] == 0
    tau[0]["scope"] = sorted(set(tau[0]["scope"]) | {6})  # but it does occur in §6
    assert any(f.startswith("\\tau:") for f in evaluate(src, cat, bad, gold)["gold"]["failures"])


def test_grounding_stems_inflections_and_hyphens_symmetrically():
    from texmine.evaluate import doc_vocabulary, grounding

    vocab = doc_vocabulary("the outcomes, two densities, the rows, a spectral gap")
    for gloss in ("an outcome", "a density", "a row", "the spectral-gap"):
        assert grounding(gloss, vocab)[0] == 1.0, gloss


def _dense_fails(mutate, gold="gold.8c1626d2.json"):
    src, cat, gl, g = _load_dense(gold)
    bad = copy.deepcopy(gl)
    mutate(bad["families"], cat["families"])
    return evaluate(src, cat, bad, g)["gold"]["failures"]


def test_negated_reading_neither_satisfies_must_nor_trips_must_not():
    def negate(f, _):
        for x in f["\\lambda"]["senses"]:
            if "singular" in x["gloss"]:
                x["gloss"] = "not a singular value; the step size"
    for name in ("gold.json", "gold.8c1626d2.json"):
        assert any(x.startswith("\\lambda:") for x in _dense_fails(negate, name)), name

    def affirm_cost(f, _):
        f["\\mathcal{C}"]["senses"][0]["gloss"] = "the cost matrix, an affine object"
    assert any("'cost'" in x for x in _dense_fails(affirm_cost))
    # the committed gloss carries the disclaimer "(not the cost matrix $C$)" and passes (see above)


def test_dead_sense_cannot_carry_a_reading():
    def kill(f, cf):
        occurs = cf["\\lambda"]["sections"]
        dead = next(x for x in range(20) if x not in occurs)
        for x in f["\\lambda"]["senses"]:
            x["scope"] = [dead] if "singular" in x["gloss"] else sorted(occurs)
    for name in ("gold.json", "gold.8c1626d2.json"):
        assert any("never occurs" in x for x in _dense_fails(kill, name)), name


def test_dense_gold_catches_direction_swaps_of_paired_symbols():
    # source/target, row/column and function/matrix pairs: before the review of 2026-11-29 both
    # independent gold sets checked each pair with the same words, so a swap passed them both
    for name in ("gold.json", "gold.8c1626d2.json"):
        src, cat, gl, gold = _load_dense(name)
        for x, y in (("\\mu", "\\nu"), ("a", "b"), ("u", "v"), ("c", "C")):
            bad = copy.deepcopy(gl)
            bad["families"][x], bad["families"][y] = gl["families"][y], gl["families"][x]
            fails = evaluate(src, cat, bad, gold)["gold"]["failures"]
            for key in (x, y):
                assert any(f.startswith(key + ":") for f in fails), (name, x, y, key, fails)
