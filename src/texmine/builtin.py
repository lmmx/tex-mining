"""Deterministic glosses for standard notation.

The point is token economy: no LLM should be asked what ``\\in`` or ``\\mathbb{R}``
means. Families whose *every* occurrence resolves here are annotated without inference
(unless the document visibly redefines them, which the definition miner detects and
which then *does* trigger an LLM job).

Categories drive both rendering (which atoms are safe/useful to wrap) and planning.
"""

from __future__ import annotations

GREEK = {
    "\\alpha", "\\beta", "\\gamma", "\\delta", "\\epsilon", "\\varepsilon", "\\zeta", "\\eta",
    "\\theta", "\\vartheta", "\\iota", "\\kappa", "\\varkappa", "\\lambda", "\\mu", "\\nu",
    "\\xi", "\\omicron", "\\pi", "\\varpi", "\\rho", "\\varrho", "\\sigma", "\\varsigma",
    "\\tau", "\\upsilon", "\\phi", "\\varphi", "\\chi", "\\psi", "\\omega", "\\Gamma",
    "\\Delta", "\\Theta", "\\Lambda", "\\Xi", "\\Pi", "\\Sigma", "\\Upsilon", "\\Phi", "\\Psi",
    "\\Omega", "\\varGamma", "\\varDelta", "\\varTheta", "\\varLambda", "\\varXi", "\\varPi",
    "\\varSigma", "\\varUpsilon", "\\varPhi", "\\varPsi", "\\varOmega", "\\digamma",
}
#: letter-like symbols that behave as identifiers
LETTERLIKE = {"\\ell", "\\hbar", "\\hslash", "\\imath", "\\jmath", "\\aleph", "\\beth",
              "\\gimel", "\\daleth", "\\wp", "\\Re", "\\Im", "\\eth", "\\mho"}

# (category, gloss). Categories: rel, bin, op (big operator), arrow, func, logic, set,
# delim, dots, const, misc.  Glosses are deliberately short and context-free.
B: dict[str, tuple[str, str]] = {}


def _add(cat: str, table: dict[str, str]) -> None:
    for k, v in table.items():
        B[k] = (cat, v)


_add("rel", {
    "=": "equals", "\\neq": "is not equal to", "\\ne": "is not equal to",
    "<": "is less than", ">": "is greater than",
    "\\leq": "is less than or equal to", "\\le": "is less than or equal to",
    "\\leqslant": "is less than or equal to", "\\geq": "is greater than or equal to",
    "\\ge": "is greater than or equal to", "\\geqslant": "is greater than or equal to",
    "\\ll": "is much less than", "\\gg": "is much greater than",
    "\\approx": "is approximately equal to", "\\simeq": "is asymptotically equal / similar to",
    "\\sim": "is distributed as / is similar to", "\\cong": "is isomorphic / congruent to",
    "\\equiv": "is identical / congruent to (or: is defined as)", "\\propto": "is proportional to",
    "\\coloneqq": "is defined as", "\\eqqcolon": "defines", "\\triangleq": "is defined as",
    "\\doteq": "is defined as / approaches", "\\in": "is an element of",
    "\\notin": "is not an element of", "\\ni": "contains as an element",
    "\\subset": "is a subset of", "\\subseteq": "is a subset of (or equal to)",
    "\\subsetneq": "is a proper subset of", "\\supset": "is a superset of",
    "\\supseteq": "is a superset of (or equal to)", "\\mid": "divides / such that",
    "\\nmid": "does not divide", "\\parallel": "is parallel to", "\\perp": "is perpendicular / orthogonal to",
    "\\models": "models / satisfies", "\\vdash": "proves / entails", "\\dashv": "is left adjoint to",
    "\\prec": "precedes", "\\succ": "succeeds", "\\preceq": "precedes or equals",
    "\\succeq": "succeeds or equals",
})
_add("arrow", {
    "\\to": "maps to / tends to", "\\rightarrow": "maps to / tends to / implies",
    "\\leftarrow": "is assigned / comes from", "\\gets": "is assigned",
    "\\mapsto": "is sent to", "\\Rightarrow": "implies", "\\implies": "implies",
    "\\Leftarrow": "is implied by", "\\impliedby": "is implied by",
    "\\Leftrightarrow": "if and only if", "\\iff": "if and only if",
    "\\leftrightarrow": "corresponds to", "\\longrightarrow": "maps to / tends to",
    "\\longmapsto": "is sent to", "\\hookrightarrow": "embeds into (injection)",
    "\\twoheadrightarrow": "maps onto (surjection)", "\\rightleftharpoons": "is in equilibrium with",
    "\\uparrow": "increases to", "\\downarrow": "decreases to",
})
_add("bin", {
    "+": "plus", "-": "minus", "\\pm": "plus or minus", "\\mp": "minus or plus",
    "\\times": "times / Cartesian product", "\\cdot": "times / inner product", "\\div": "divided by",
    "\\ast": "convolution / operation", "*": "times / convolution / operation", "\\star": "operation",
    "\\circ": "composed with", "\\bullet": "operation / bullet", "\\cup": "union",
    "\\cap": "intersection", "\\setminus": "set difference", "\\backslash": "set difference / quotient",
    "\\oplus": "direct sum / exclusive or", "\\otimes": "tensor product",
    "\\odot": "element-wise product", "\\wedge": "and / wedge product", "\\land": "and",
    "\\vee": "or", "\\lor": "or", "\\sqcup": "disjoint union", "\\triangle": "symmetric difference",
    "\\bmod": "modulo", "\\amalg": "coproduct",
})
_add("op", {
    "\\sum": "sum over", "\\prod": "product over", "\\coprod": "coproduct over",
    "\\int": "integral", "\\iint": "double integral", "\\iiint": "triple integral",
    "\\oint": "contour integral", "\\bigcup": "union over", "\\bigcap": "intersection over",
    "\\bigoplus": "direct sum over", "\\bigotimes": "tensor product over",
    "\\bigvee": "join / disjunction over", "\\bigwedge": "meet / conjunction over",
    "\\bigsqcup": "disjoint union over", "\\lim": "limit", "\\limsup": "limit superior",
    "\\liminf": "limit inferior", "\\sup": "supremum", "\\inf": "infimum", "\\max": "maximum",
    "\\min": "minimum", "\\argmax": "argument of the maximum", "\\argmin": "argument of the minimum",
    "\\det": "determinant", "\\Pr": "probability", "\\gcd": "greatest common divisor",
})
_add("func", {
    "\\sin": "sine", "\\cos": "cosine", "\\tan": "tangent", "\\cot": "cotangent",
    "\\sec": "secant", "\\csc": "cosecant", "\\arcsin": "inverse sine", "\\arccos": "inverse cosine",
    "\\arctan": "inverse tangent", "\\sinh": "hyperbolic sine", "\\cosh": "hyperbolic cosine",
    "\\tanh": "hyperbolic tangent", "\\exp": "exponential", "\\log": "logarithm",
    "\\ln": "natural logarithm", "\\lg": "logarithm (base 2 or 10)", "\\deg": "degree",
    "\\dim": "dimension", "\\ker": "kernel", "\\hom": "homomorphisms", "\\arg": "argument",
    "\\partial": "partial derivative / boundary", "\\nabla": "gradient (nabla)",
})
_add("logic", {
    "\\forall": "for all", "\\exists": "there exists", "\\nexists": "there does not exist",
    "\\neg": "not", "\\lnot": "not", "\\top": "true / top", "\\bot": "false / bottom",
    "\\therefore": "therefore", "\\because": "because",
})
_add("set", {
    "\\emptyset": "the empty set", "\\varnothing": "the empty set",
    "\\mathbb{N}": "the natural numbers", "\\mathbb{Z}": "the integers",
    "\\mathbb{Q}": "the rational numbers", "\\mathbb{R}": "the real numbers",
    "\\mathbb{C}": "the complex numbers", "\\mathbb{E}": "expectation",
    "\\mathbb{P}": "probability", "\\infty": "infinity",
})
_add("dots", {"\\ldots": "and so on", "\\cdots": "and so on", "\\dots": "and so on",
              "\\vdots": "and so on (vertically)", "\\ddots": "and so on (diagonally)"})
_add("delim", {"\\langle": "angle bracket (inner product / tuple)", "\\rangle": "angle bracket",
               "\\lfloor": "floor", "\\rfloor": "floor", "\\lceil": "ceiling", "\\rceil": "ceiling",
               "|": "absolute value / cardinality / norm", "\\|": "norm", "\\vert": "absolute value",
               "\\Vert": "norm"})

#: categories that are *never* sent to an LLM by default
DETERMINISTIC_CATEGORIES = {"rel", "arrow", "bin", "op", "func", "logic", "set", "dots", "delim"}

#: superscripts that are almost always operations, not part of a symbol's identity
POWER_LIKE_SUPS = {"-1": "inverse", "2": "squared", "3": "cubed", "T": "transpose",
                   "\\top": "transpose", "\\intercal": "transpose", "\\dagger": "adjoint",
                   "*": "conjugate / dual / optimum", "\\ast": "conjugate / dual / optimum",
                   "\\star": "optimum / dual", "\\perp": "orthogonal complement", "c": "complement",
                   "\\complement": "complement"}


def lookup(key: str) -> tuple[str, str] | None:
    return B.get(key)


def is_greek(cmd: str) -> bool:
    return cmd in GREEK


def is_letterlike(cmd: str) -> bool:
    return cmd in GREEK or cmd in LETTERLIKE
