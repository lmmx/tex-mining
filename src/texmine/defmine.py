"""Definition-sentence mining: the deterministic replacement for "read the whole document".

For each (family, span) pair we score the sentence around the span against patterns that
writers use to introduce notation ("let $x$ be", "where $x$ denotes", "denote by $x$ the",
"$x = …$"). The top-scoring sentences are what the annotator sees first, so the prompt
holds the author's own definition and not a random mention. This is the main lever for
keeping prompts small without losing faithfulness.

Patterns are deliberately multilingual (en/fr/de seeded). Add more in a PR.
"""

from __future__ import annotations

import re

S = "⟦S⟧"  # the target span placeholder
M = "⟦M⟧"  # any other math span

_P: list[tuple[str, float, str]] = [
    # english
    (rf"\blet {S} (?:be|denote|stand for)\b", 1.0, "let-be"),
    (rf"\bwhere {S} (?:is|are|denotes|represents|stands for|means)\b", 1.0, "where-is"),
    (rf"\bwhere (?:{S},? and {M}|{M},? and {S}|(?:{M}, )+{S},? and {M}) (?:are|denote|represent)\b", 0.9, "where-are"),
    (rf"\b(?:we )?write {S} for\b", 0.9, "write-for"),
    (rf"\bdenot\w* (?:by )?{S}", 0.95, "denote-by"),
    (rf"\bdefine {S}|{S} (?:is|are) defined\b", 0.95, "define"),
    (rf"{S} (?:denotes|represents|stands for|will denote|is called|is termed|refers to)\b", 0.9, "x-denotes"),
    (rf"\b(?:we )?(?:write|call|name|label)(?:ed|s)? (?:it |this |them )?{S}", 0.8, "call"),
    (rf"\bwith {S} (?:the|a|an|being)\b", 0.7, "with-the"),
    (rf"{S},? (?:the|a|an) [\w\- ]{{2,40}}?[,.;)]", 0.65, "appositive-after"),
    (rf"{S} (?:is|are) (?:the|a|an|our)\b", 0.6, "x-is-the"),
    (rf"\bconsider (?:a |an |the |some )?(?:[\w\-]+ )?{S}", 0.5, "consider"),
    (rf"\b(?:the|a|an|of|its|their|our|this|that|these|those|some|each|every|any|all|positive|negative) (?:[\w\-]+ ){{0,4}}{S}", 0.4, "appositive-before"),
    (rf"{S} \(", 0.3, "paren-gloss"),
    # french
    (rf"\bsoit {S}|\bsoient {S}", 1.0, "fr-soit"),
    (rf"\boù {S} (?:est|sont|désigne|représente)\b", 1.0, "fr-ou-est"),
    (rf"\b(?:on )?not(?:e|ons|era) (?:par )?{S}", 0.95, "fr-note"),
    (rf"{S} (?:désigne|représente)\b", 0.9, "fr-designe"),
    (rf"\bappel(?:ons|le|lera) {S}", 0.8, "fr-appelle"),
    # german
    (rf"\bsei {S}|\bseien {S}", 1.0, "de-sei"),
    (rf"\bwobei {S}", 1.0, "de-wobei"),
    (rf"\bbezeichne {S}|{S} bezeichnet\b", 0.95, "de-bezeichne"),
]
PATTERNS = [(re.compile(p, re.I), w, name) for p, w, name in _P]

#: relations that make the LHS of an equation a definition
DEF_RELS = {"=": 0.55, ":=": 0.9, "\\coloneqq": 0.9, "\\triangleq": 0.9, "\\equiv": 0.6,
            "\\stackrel{\\text{def}}{=}": 0.95, "\\colon": 0.7, ":": 0.6, "\\in": 0.45,
            "\\subseteq": 0.35, "\\subset": 0.35, "\\sim": 0.45}


def score_sentence(sentence: str, span_id: str) -> tuple[float, str] | None:
    """Score ``sentence`` (with ``⟦sN⟧`` placeholders) as a definition of span ``span_id``."""
    tgt = f"⟦{span_id}⟧"
    if tgt not in sentence:
        return None
    s = sentence.replace(tgt, S)
    s = re.sub(r"⟦s\d+⟧", M, s)
    best = None
    for rx, w, name in PATTERNS:
        if rx.search(s):
            if best is None or w > best[0]:
                best = (w, name)
    return best


def lhs_definition(top_nodes_canon: list[str]) -> tuple[int, float, str] | None:
    """Given canonical TeX of top-level nodes, find ``LHS <rel> RHS``.

    Returns ``(rel_index, score, rel)`` when the LHS is short (≤ 8 nodes, enough for
    ``\\mathcal{E}(f, g)``).
    """
    for i, c in enumerate(top_nodes_canon[:9]):
        if c in DEF_RELS and i >= 1:
            return i, DEF_RELS[c], c
        if c == ":" and i + 1 < len(top_nodes_canon) and top_nodes_canon[i + 1] == "=":
            return i, DEF_RELS[":="], ":="
    return None
