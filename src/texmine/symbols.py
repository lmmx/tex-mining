"""Mine identifier occurrences, operators and sub-expression candidates from a parse tree.

Terminology
-----------
family
    The identity of a symbol *without* its scripts: ``x``, ``\\alpha``, ``\\mathrm{S}``,
    ``\\hat{x}``. One glossary entry (possibly with several senses) per family.
variant
    Family plus identity-bearing scripts: ``x_{i}``, ``\\mathrm{S}_{1}``, ``p_{ij}^{(t)}``,
    ``x^{*}``, ``x'``. Powers (``x^{2}``), inverses (``u^{-1}``) and transposes are *not*
    identity-bearing: they are operations on the variant.
occurrence
    One place in one span where a family appears. It records the full scripts node, so the
    renderer wraps ``x_i^2`` as a whole and KaTeX stacking is preserved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import builtin
from .macros import MAX_DEPTH, Macro, katex_builtins
from .texparse import ACCENT_CMDS, FONT_CMDS, TEXT_CMDS, Node, TexParseError, canon, parse

ARROW_X = {"\\xrightarrow", "\\xleftarrow", "\\xleftrightarrow", "\\xRightarrow", "\\xLeftarrow",
           "\\xLeftrightarrow", "\\xmapsto", "\\xlongequal", "\\xhookrightarrow", "\\xhookleftarrow",
           "\\xtwoheadrightarrow", "\\xtwoheadleftarrow", "\\xrightharpoonup", "\\xrightleftharpoons"}
FRAC_LIKE = {"\\frac": "fraction", "\\dfrac": "fraction", "\\tfrac": "fraction", "\\cfrac": "fraction",
             "\\binom": "binomial", "\\dbinom": "binomial", "\\tbinom": "binomial", "\\sqrt": "root",
             "\\overbrace": "brace", "\\underbrace": "brace", "\\overset": "overset",
             "\\underset": "underset", "\\stackrel": "overset", "\\boxed": "boxed"}
IDENTITY_SUP_MARKERS = {"*", "\\ast", "\\star", "\\dagger", "\\ddagger", "\\prime", "\\circ", "+", "-", "\\sharp", "\\flat", "\\natural"}
NONIDENT_SUP = {"-1": "inverse", "T": "transpose", "\\top": "transpose", "\\intercal": "transpose",
                "\\mathsf{T}": "transpose", "\\mathrm{T}": "transpose", "c": "complement",
                "\\complement": "complement", "\\perp": "orthogonal complement"}


@dataclass
class Occurrence:
    id: str
    span: str
    family: str
    variant: str
    category: str  # identifier | name | label | operator
    start: int  # offsets within the span's TeX
    end: int
    in_script: bool = False
    sub: str | None = None
    sup: str | None = None
    sup_role: str | None = None
    primes: int = 0
    sub_parts: list[str] = field(default_factory=list)
    sup_parts: list[str] = field(default_factory=list)
    arg: str | None = None  # filled when the occurrence heads a function application
    decorates: str | None = None  # for accents: the underlying family
    bare_arg: bool = False  # an unbraced macro argument (\frac ab): wrapping needs braces
    is_bound: bool = False  # bound dummy variable (e.g. i in \sum_{i=1}^n, x in \forall x)
    macro: str | None = None  # the user macro written in the source (\R), when family is its expansion


@dataclass
class Subexpr:
    id: str
    span: str
    kind: str  # fraction | root | binomial | apply | tuple | set | group | env | brace | ...
    start: int
    end: int
    tex: str
    head: str | None = None  # applied function family for kind == apply
    families: list[str] = field(default_factory=list)


def _strip_braces(s: str) -> str:
    while s.startswith("{") and s.endswith("}") and _balanced(s[1:-1]):
        s = s[1:-1]
    return s


def _balanced(s: str) -> bool:
    d = 0
    i = 0
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == "{":
            d += 1
        elif s[i] == "}":
            d -= 1
            if d < 0:
                return False
        i += 1
    return d == 0


def split_top_commas(s: str) -> list[str]:
    parts, depth, buf, i = [], 0, "", 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            m = re.match(r"\\[A-Za-z]+|\\.", s[i:])
            buf += m.group(0)
            i += len(m.group(0))
            continue
        if ch in "{([":
            depth += 1
        elif ch in "})]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(buf.strip())
            buf = ""
        else:
            buf += ch
        i += 1
    if buf.strip():
        parts.append(buf.strip())
    if len(parts) == 1 and re.fullmatch(r"[A-Za-z]{2,3}", parts[0]):
        # p_{ij}: two single-letter indices written without a comma
        return list(parts[0])
    return parts


def sup_role(sup: str, has_sub: bool) -> str:
    """Classify a superscript: ``index`` and ``marker`` are identity-bearing."""
    s = _strip_braces(sup)
    if s in NONIDENT_SUP:
        return NONIDENT_SUP[s]
    if s in IDENTITY_SUP_MARKERS or re.fullmatch(r"\\prime+|'+", s):
        return "marker"
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        return "power?" if has_sub else "power"  # g_x^1 (component) vs x_i^2 (square)
    if s.startswith("\\text") or s.startswith("\\mathrm{th}") or s in ("\\text{th}", "\\mathrm{th}"):
        return "text"
    if re.fullmatch(r"\(.*\)|\[.*\]|\\\{.*\\\}", s):
        return "index"  # p^{(t)}: parenthesised superscripts are labels by convention
    if has_sub:
        return "index"  # e^{t}_{z,r}: both scripts present, sup is almost always a label
    if re.fullmatch(r"[A-Za-z]|\\[a-zA-Z]+", s) and s not in builtin.GREEK:
        return "power?"  # x^n: ambiguous; not identity-bearing, flagged for the annotator
    return "power?"


def _builtin_category(key: str) -> str:
    cat = builtin.lookup(key)[0]
    return "constant" if cat in ("set", "dots") else "operator"


def expansion(node: Node, macros: dict[str, Macro] | None) -> Node | None:
    """The single node a user-macro invocation expands to, or ``None``.

    For identity only: ``\\R`` → ``\\mathbb{R}``; ``\\vect{x}`` → ``\\mathbf{x}``. An expansion
    that is not one node (``\\abs{x}`` → ``\\left|x\\right|`` is one; ``\\RR`` → ``\\mathbb{R}^2``
    is a scripts node) is returned as parsed; callers decide what it denotes.
    """
    if not macros or node.kind not in ("atom", "cmd"):
        return None
    m = macros.get(node.name or node.text)
    if m is None or not m.supported:
        return None
    # TeX strips one pair of braces from a delimited argument: \vect{v} passes v, not {v}
    args = [canon(a)[1:-1] if a.kind == "group" else canon(a) for a in node.args]
    if m.default is not None:
        args.insert(0, _join_opt(node.opt) if node.opt is not None else m.default)
    try:
        tree = parse(m.expand(args), macros)
    except (TexParseError, RecursionError):
        return None
    items = [c for c in tree.children if c.kind != "space"]
    return items[0] if len(items) == 1 else None


def _join_opt(opt: Node) -> str:
    return "".join(canon(c) for c in opt.children)


def ident_key(node: Node, macros: dict[str, Macro] | None = None, depth: int = 0
              ) -> tuple[str, str, str | None] | None:
    """Return ``(family_key, category, decorates)`` if ``node`` is a symbol-like atom.

    A user macro denotes whatever its expansion denotes, so ``\\R`` and ``\\mathbb{R}`` share
    the family key ``\\mathbb{R}``.
    """
    if macros and depth < MAX_DEPTH:
        e = expansion(node, macros)
        if e is not None:
            if e.kind == "scripts" and e.base is not None:
                e = e.base  # \Rn -> \mathbb{R}^n: an occurrence of the family \mathbb{R}
            return ident_key(e, macros, depth + 1)
        if node.kind in ("atom", "cmd") and (node.name or node.text) in macros:
            return None  # a user macro that expands to several nodes: never a builtin's identity
    k = node.kind
    if k == "atom":
        t = node.text
        if len(t) == 1 and t.isalpha():
            return t, "identifier", None
        if builtin.is_letterlike(t):
            return t, "identifier", None
        if builtin.lookup(t):
            return t, _builtin_category(t), None
        return None
    if k == "cmd":
        name = node.name
        if name in FONT_CMDS or name in ACCENT_CMDS:
            c = canon(node)
            if builtin.lookup(c):
                return c, _builtin_category(c), None
            arg = node.args[0] if node.args else None
            inner = canon(arg)
            inner_s = _strip_braces(inner)
            if name in FONT_CMDS:
                if re.fullmatch(r"[A-Za-z]|\\[A-Za-z]+|\d", inner_s) and (
                    len(inner_s) == 1 or builtin.is_letterlike(inner_s)
                ):
                    return c, "identifier", None
                if re.fullmatch(r"[A-Za-z]{2,}", inner_s):
                    return c, "name", None
                return None
            # accent: decorates an identifier?
            sub = arg.children[0] if arg is not None and arg.kind == "group" and len(
                [x for x in arg.children if x.kind != "space"]) == 1 else arg
            if sub is not None and sub.kind == "group":
                sub = next((x for x in sub.children if x.kind != "space"), None)
            base = ident_key(sub, macros, depth + 1) if sub is not None else None
            if base and base[1] == "identifier":
                return c, "identifier", base[0]
            return None
        if name in ("\\operatorname", "\\operatorname*"):
            return canon(node), "name", None
        if name in ARROW_X:
            return canon(node), "operator", None
    return None


def _macro_name(node: Node, macros: dict[str, Macro]) -> str | None:
    name = node.name or node.text
    return name if node.kind in ("atom", "cmd") and name in macros else None


class _Miner:
    def __init__(self, span_id: str, src: str, occ_counter: list[int], sub_counter: list[int],
                 macros: dict[str, Macro] | None = None):
        self.macros = macros or {}
        self.span = span_id
        self.src = src
        self.occs: list[Occurrence] = []
        self.subs: list[Subexpr] = []
        self.oc = occ_counter
        self.sc = sub_counter

    # ----------------------------------------------------------- ids
    def _oid(self) -> str:
        self.oc[0] += 1
        return f"o{self.oc[0]}"

    def _xid(self) -> str:
        self.sc[0] += 1
        return f"x{self.sc[0]}"

    # ----------------------------------------------------------- traversal
    def visit_seq(self, nodes: list[Node], in_script: bool) -> None:
        items = [n for n in nodes if n.kind != "space"]
        i = 0
        while i < len(items):
            n = items[i]
            occ = self.visit(n, in_script)
            # function application: <ident>(...) or <ident>\left(...\right)
            if occ is not None and occ.category in ("identifier", "name") and i + 1 < len(items):
                nxt = items[i + 1]
                close = None
                if nxt.kind == "atom" and nxt.text == "(":
                    close = self._match_paren(items, i + 1)
                elif nxt.kind == "leftright" and nxt.name.startswith("("):
                    close = i + 1
                if close is not None:
                    end_node = items[close]
                    if nxt.kind == "leftright":
                        arg_src = canon(Node("seq", 0, 0, children=nxt.children))
                    else:
                        arg_src = canon(Node("seq", 0, 0, children=items[i + 2:close]))
                    occ.arg = arg_src
                    if not in_script:
                        self.subs.append(Subexpr(self._xid(), self.span, "apply", n.start, end_node.end,
                                                 self.src[n.start:end_node.end], head=occ.family))
                    if nxt.kind == "leftright":
                        self.visit_seq(nxt.children, in_script)
                    else:
                        self.visit_seq(items[i + 2:close], in_script)
                    i = close + 1
                    continue
            # bare parenthesised tuple / brace set at this level
            if n.kind == "atom" and n.text in ("(", "\\{") and not in_script:
                close = self._match_paren(items, i) if n.text == "(" else self._match_set(items, i)
                if close is not None:
                    inner = items[i + 1:close]
                    has_comma = any(x.kind == "atom" and x.text == "," for x in inner)
                    if has_comma or n.text == "\\{":
                        self.subs.append(Subexpr(self._xid(), self.span, "tuple" if n.text == "(" else "set",
                                                 n.start, items[close].end, self.src[n.start:items[close].end]))
                    self.visit_seq(inner, in_script)
                    i = close + 1
                    continue
            i += 1

    @staticmethod
    def _match_paren(items: list[Node], i: int) -> int | None:
        depth = 0
        for j in range(i, len(items)):
            x = items[j]
            if x.kind == "atom" and x.text == "(":
                depth += 1
            elif x.kind == "atom" and x.text == ")":
                depth -= 1
                if depth == 0:
                    return j
        return None

    @staticmethod
    def _match_set(items: list[Node], i: int) -> int | None:
        depth = 0
        for j in range(i, len(items)):
            x = items[j]
            if x.kind == "atom" and x.text == "\\{":
                depth += 1
            elif x.kind == "atom" and x.text == "\\}":
                depth -= 1
                if depth == 0:
                    return j
        return None

    def visit(self, n: Node, in_script: bool) -> Occurrence | None:
        k = n.kind
        if k in ("seq", "group"):
            if n.name == "raw":
                return None
            self.visit_seq(n.children, in_script)
            return None
        if k == "env":
            if not in_script and n.name not in ("aligned", "align", "align*", "gathered", "equation", "split"):
                self.subs.append(Subexpr(self._xid(), self.span, "env", n.start, n.end, self.src[n.start:n.end]))
            self.visit_seq(n.children, in_script)
            return None
        if k == "leftright":
            if not in_script:
                self.subs.append(Subexpr(self._xid(), self.span, "group", n.start, n.end, self.src[n.start:n.end]))
            self.visit_seq(n.children, in_script)
            return None
        if k == "scripts":
            return self.visit_scripts(n, in_script)
        idk = ident_key(n, self.macros)
        if idk is not None:
            fam, cat, dec = idk
            occ = Occurrence(self._oid(), self.span, fam, fam, cat, n.start, n.end, in_script, decorates=dec,
                             macro=_macro_name(n, self.macros))
            self.occs.append(occ)
            if k == "cmd" and n.name in ARROW_X:
                for a in n.args:
                    self.visit(a, True)
                if n.opt is not None:
                    self.visit(n.opt, True)
            return occ
        if k == "cmd":
            if n.name in TEXT_CMDS:
                return None
            kind = FRAC_LIKE.get(n.name)
            if kind and not in_script:
                self.subs.append(Subexpr(self._xid(), self.span, kind, n.start, n.end, self.src[n.start:n.end]))
            if n.opt is not None:
                self.visit(n.opt, in_script)
            for a in n.args:
                if a.name != "raw":
                    occ = self.visit(a, in_script)
                    if occ is not None and a.kind != "group":
                        occ.bare_arg = True
            return None
        return None

    def visit_scripts(self, n: Node, in_script: bool) -> Occurrence | None:
        base = n.base
        assert base is not None
        idk = ident_key(base, self.macros)
        sub_c = _strip_braces(canon(n.sub)) if n.sub is not None else None
        sup_c = _strip_braces(canon(n.sup)) if n.sup is not None else None
        occ = None
        if idk is not None:
            fam, cat, dec = idk
            role = sup_role(sup_c, sub_c is not None) if sup_c is not None else None
            variant = fam + "'" * n.primes
            if sub_c is not None:
                variant += "_{" + sub_c + "}"
            if sup_c is not None and role in ("index", "marker"):
                variant += "^{" + sup_c + "}"
            occ = Occurrence(self._oid(), self.span, fam, variant, cat, n.start, n.end, in_script,
                             sub=sub_c, sup=sup_c, sup_role=role, primes=n.primes,
                             sub_parts=split_top_commas(sub_c) if sub_c else [],
                             sup_parts=split_top_commas(_strip_braces(sup_c.strip("()"))) if sup_c and role == "index" else [],
                             decorates=dec, macro=_macro_name(base, self.macros))
            self.occs.append(occ)
            if base.kind == "cmd" and base.name in ARROW_X:
                for a in base.args:
                    self.visit(a, True)
        elif base.kind == "atom" and base.text.isdigit() and sub_c is not None:
            fam = canon(n)
            occ = Occurrence(self._oid(), self.span, fam, fam, "label", n.start, n.end, in_script,
                             sub=sub_c, sup=sup_c, sub_parts=split_top_commas(sub_c))
            self.occs.append(occ)
        else:
            self.visit(base, in_script)
        for part in (n.sub, n.sup):
            if part is not None:
                inner = self.visit(part, True)
                if inner is not None and part.kind != "group":
                    inner.bare_arg = True
        return occ


_BIG_BINDERS = frozenset({
    "\\sum", "\\prod", "\\coprod", "\\bigcup", "\\bigcap", "\\bigoplus", "\\bigotimes",
    "\\bigvee", "\\bigwedge", "\\bigsqcup", "\\biguplus", "\\lim", "\\limsup", "\\liminf",
    "\\sup", "\\inf", "\\max", "\\min", "\\arg", "\\argmin", "\\argmax",
})
_INTEGRALS = frozenset({"\\int", "\\iint", "\\iiint", "\\oint"})
_QUANTIFIERS = frozenset({"\\forall", "\\exists", "\\nexists"})


def _has_integral(node: Node) -> bool:
    if node.kind == "atom" and node.text in _INTEGRALS:
        return True
    if node.base is not None and _has_integral(node.base):
        return True
    return any(_has_integral(c) for c in node.children) or any(_has_integral(a) for a in node.args)


def _first_ident_in(node: Node | None, macros: dict[str, Macro] | None = None) -> str | None:
    if node is None:
        return None
    idk = ident_key(node, macros)
    if idk is not None and idk[1] == "identifier":
        return idk[0]
    for c in node.children:
        res = _first_ident_in(c, macros)
        if res:
            return res
    for a in node.args:
        res = _first_ident_in(a, macros)
        if res:
            return res
    if node.base is not None:
        return _first_ident_in(node.base, macros)
    return None


def _extract_bound_families(tree: Node, macros: dict[str, Macro] | None = None) -> set[str]:
    """Identify variable families locally bound inside a single math span AST."""
    bound: set[str] = set()
    has_int = _has_integral(tree)

    def _walk(node: Node) -> None:
        if node.kind == "scripts" and node.base is not None and node.sub is not None:
            btxt = node.base.text if node.base.kind == "atom" else node.base.name
            if btxt in _BIG_BINDERS:
                sub_items = [c for c in (node.sub.children if node.sub.kind == "group" else [node.sub]) if c.kind != "space"]
                if sub_items:
                    first = _first_ident_in(sub_items[0], macros)
                    if first:
                        bound.add(first)

        items = [c for c in node.children if c.kind != "space"]
        for idx, ch in enumerate(items):
            if ch.kind == "atom" and ch.text in _QUANTIFIERS and idx + 1 < len(items):
                v = _first_ident_in(items[idx + 1], macros)
                if v:
                    bound.add(v)
            if has_int and idx + 1 < len(items) and canon(ch) in ("d", "\\mathrm{d}"):
                v = _first_ident_in(items[idx + 1], macros)
                if v:
                    bound.add(v)
            if ch.kind == "atom" and ch.text == "\\{" and idx + 2 < len(items):
                close = _Miner._match_set(items, idx)
                if close is not None:
                    inner = items[idx + 1 : close]
                    if any(x.kind == "atom" and x.text in ("|", ":", "\\mid") for x in inner):
                        v = _first_ident_in(inner[0], macros)
                        if v:
                            bound.add(v)
            _walk(ch)

        if node.kind == "leftright" and node.name.startswith("\\{"):
            if any(x.kind == "atom" and x.text in ("|", ":", "\\mid") for x in items):
                v = _first_ident_in(items[0], macros) if items else None
                if v:
                    bound.add(v)

        for a in node.args:
            _walk(a)
        for part in (node.base, node.sub, node.sup, node.opt):
            if part is not None:
                _walk(part)

    _walk(tree)
    return bound


_KATEX = katex_builtins()


def mine(span_id: str, tex: str, tree: Node, occ_counter: list[int], sub_counter: list[int],
         macros: dict[str, Macro] | None = None) -> tuple[list[Occurrence], list[Subexpr]]:
    """``tree`` must have been parsed with the same ``macros`` (for argument arity)."""
    macros = {**_KATEX, **(macros or {})}  # KaTeX's aliases are all 0-ary: arity is unaffected
    m = _Miner(span_id, tex, occ_counter, sub_counter, macros)
    m.visit(tree, False)
    bound_fams = _extract_bound_families(tree, macros)
    if bound_fams:
        for o in m.occs:
            if o.category == "identifier" and o.family in bound_fams:
                o.is_bound = True
    # attach contained families to sub-expressions (deterministic, used in prompts)
    for x in m.subs:
        fams = []
        for o in m.occs:
            if x.start <= o.start and o.end <= x.end and o.category != "operator" and o.family not in fams:
                fams.append(o.family)
        x.families = fams
    # drop sub-expressions that coincide exactly with a single occurrence or with the whole span
    whole = (len(tex) - len(tex.lstrip()), len(tex.rstrip()))
    seen = set()
    subs = []
    for x in m.subs:
        key = (x.start, x.end)
        if key in seen or key == whole:
            continue
        seen.add(key)
        subs.append(x)
    return m.occs, subs
