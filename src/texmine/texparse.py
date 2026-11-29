"""A small, offset-preserving parser for the math subset of TeX that KaTeX/MathJax accept.

Design goals (in priority order):

1. Every node carries exact ``start``/``end`` offsets into the source string, so later
   stages can *insert* wrappers (``\\htmlData{...}{...}``) without re-serialising.
   Re-serialising would risk changing the author's rendering; insertion can't.
2. Never silently mis-parse: unbalanced input raises :class:`TexParseError` and the
   caller skips that span (it is reported, never rewritten).
3. Know the arity of common commands so that ``\\frac{a}{b}``, ``\\mathrm{S}_1``,
   ``\\xrightarrow[below]{above}`` etc. become structured nodes. Unknown commands are
   treated as 0-ary atoms, which is the safe default for insertion (we never wrap
   *inside* something we do not understand).

This is intentionally stdlib-only so that a skill can run it anywhere Python 3.10+ is.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from .macros import DEF_CMDS, Macro, define, from_definition

__all__ = ["Node", "TexParseError", "parse", "canon", "walk", "definitions"]


class TexParseError(ValueError):
    def __init__(self, msg: str, pos: int):
        super().__init__(f"{msg} at offset {pos}")
        self.pos = pos


# --------------------------------------------------------------------------- arity tables

#: font-switching commands taking one argument; the argument is "styled" content
FONT_CMDS = {
    "\\mathrm", "\\mathbf", "\\mathit", "\\mathcal", "\\mathbb", "\\mathfrak", "\\mathsf",
    "\\mathtt", "\\mathscr", "\\boldsymbol", "\\bm", "\\pmb", "\\mathnormal", "\\Bbb",
    "\\bold", "\\frak", "\\cal",
}
#: accents / decorations taking one argument
ACCENT_CMDS = {
    "\\hat", "\\bar", "\\tilde", "\\vec", "\\dot", "\\ddot", "\\dddot", "\\check", "\\breve",
    "\\acute", "\\grave", "\\mathring", "\\widehat", "\\widetilde", "\\widecheck",
    "\\overline", "\\underline", "\\overrightarrow", "\\overleftarrow", "\\overleftrightarrow",
    "\\underrightarrow", "\\underleftarrow", "\\utilde", "\\overgroup", "\\undergroup",
}
#: commands whose single argument is *text*, not math (we never descend into these)
TEXT_CMDS = {
    "\\text", "\\textrm", "\\textit", "\\textbf", "\\textsf", "\\texttt", "\\textnormal",
    "\\mbox", "\\textup", "\\textmd", "\\emph", "\\hbox",
}
#: other 1-arg commands (math content)
ONE_ARG = {
    "\\sqrt", "\\operatorname", "\\operatorname*", "\\mathop", "\\mathrel", "\\mathbin",
    "\\mathord", "\\mathpunct", "\\mathopen", "\\mathclose", "\\mathinner", "\\boxed",
    "\\cancel", "\\bcancel", "\\xcancel", "\\sout", "\\phantom", "\\hphantom", "\\vphantom",
    "\\smash", "\\substack", "\\overbrace", "\\underbrace", "\\label", "\\tag", "\\tag*",
    "\\ref", "\\eqref", "\\hspace", "\\hspace*", "\\kern", "\\mkern", "\\mskip", "\\hskip",
    "\\url", "\\color", "\\llap", "\\rlap", "\\clap", "\\mathllap", "\\mathrlap", "\\mathclap",
    "\\pod", "\\pmod", "\\vcenter",
    "\\xrightarrow", "\\xleftarrow", "\\xleftrightarrow", "\\xRightarrow", "\\xLeftarrow",
    "\\xLeftrightarrow", "\\xmapsto", "\\xlongequal", "\\xhookrightarrow", "\\xhookleftarrow",
    "\\xtwoheadrightarrow", "\\xtwoheadleftarrow", "\\xrightharpoonup", "\\xrightleftharpoons",
} | ACCENT_CMDS | FONT_CMDS | TEXT_CMDS
TWO_ARG = {
    "\\frac", "\\dfrac", "\\tfrac", "\\cfrac", "\\binom", "\\dbinom", "\\tbinom",
    "\\overset", "\\underset", "\\stackrel", "\\textcolor", "\\colorbox", "\\href",
    "\\htmlData", "\\htmlClass", "\\htmlId", "\\htmlStyle", "\\data", "\\class",
    "\\cssId", "\\style",
}
#: commands whose *first* argument is raw (a key, colour, URL...) rather than math
RAW_FIRST_ARG = {"\\htmlData", "\\htmlClass", "\\htmlId", "\\htmlStyle", "\\data", "\\class",
                 "\\cssId", "\\style", "\\href", "\\textcolor", "\\colorbox"}
#: commands whose only argument is raw
RAW_ONLY_ARG = {"\\label", "\\ref", "\\eqref", "\\url", "\\color", "\\hspace", "\\hspace*",
                "\\kern", "\\mkern", "\\mskip", "\\hskip", "\\tag", "\\tag*"}
#: commands that may take an optional [..] first argument
OPT_ARG = {"\\sqrt", "\\xrightarrow", "\\xleftarrow", "\\xleftrightarrow", "\\xRightarrow",
           "\\xLeftarrow", "\\xLeftrightarrow", "\\xmapsto", "\\xlongequal", "\\xhookrightarrow",
           "\\xhookleftarrow", "\\xtwoheadrightarrow", "\\xtwoheadleftarrow",
           "\\xrightharpoonup", "\\xrightleftharpoons", "\\cfrac"}
#: delimiter-sizing commands consume the following delimiter token
DELIM_SIZERS = {
    "\\big", "\\Big", "\\bigg", "\\Bigg", "\\bigl", "\\Bigl", "\\biggl", "\\Biggl", "\\bigr",
    "\\Bigr", "\\biggr", "\\Biggr", "\\bigm", "\\Bigm", "\\biggm", "\\Biggm",
}


# --------------------------------------------------------------------------- data model

@dataclass
class Node:
    """A parse-tree node. ``kind`` is one of:

    ``atom``      a single char (letter, digit, punctuation, ``'`` …) or a 0-ary command
    ``group``     ``{ ... }``; ``children`` holds the body
    ``cmd``       a command with arguments; ``name``, ``args`` (list of Node), ``opt``
    ``scripts``   ``base`` with ``sub``/``sup``/``primes``
    ``env``       ``\\begin{name} ... \\end{name}``; ``children`` holds the body
    ``leftright`` ``\\left<d> ... \\right<d>``; ``children`` body, ``name`` = ``ldelim|rdelim``
    ``space``     whitespace / spacing command / comment (kept for offsets, ignored semantically)
    ``seq``       the root node
    """

    kind: str
    start: int
    end: int
    text: str = ""
    name: str = ""
    children: list[Node] = field(default_factory=list)
    args: list[Node] = field(default_factory=list)
    opt: Node | None = None
    base: Node | None = None
    sub: Node | None = None
    sup: Node | None = None
    primes: int = 0

    def body(self) -> list[Node]:
        return self.children

    def __repr__(self) -> str:  # compact repr for debugging/tests
        if self.kind == "atom":
            return f"Atom({self.text!r}@{self.start})"
        if self.kind == "scripts":
            return f"Scripts({self.base!r}, sub={self.sub!r}, sup={self.sup!r}, primes={self.primes})"
        if self.kind == "cmd":
            return f"Cmd({self.name}, {self.args!r})"
        if self.kind in ("group", "seq", "env", "leftright"):
            return f"{self.kind.capitalize()}{'[' + self.name + ']' if self.name else ''}({self.children!r})"
        return f"{self.kind}({self.text!r})"


SPACING_CMDS = {"\\,", "\\:", "\\;", "\\!", "\\ ", "\\quad", "\\qquad", "\\enspace",
                "\\thinspace", "\\medspace", "\\thickspace", "\\negthinspace", "\\negmedspace",
                "\\negthickspace", "\\nobreak", "\\allowbreak", "\\>", "\\space", "\\nobreakspace"}


# --------------------------------------------------------------------------- lexer

@dataclass
class Tok:
    kind: str  # cmd, char, lbrace, rbrace, sup, sub, prime, ws, comment, amp, eof
    text: str
    start: int
    end: int


def _lex(src: str) -> list[Tok]:
    toks: list[Tok] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "\\":
            if i + 1 >= n:
                raise TexParseError("trailing backslash", i)
            j = i + 1
            if src[j].isalpha():
                while j < n and src[j].isalpha():
                    j += 1
                if j < n and src[j] == "*" and src[i:j] in ("\\operatorname", "\\tag", "\\hspace"):
                    j += 1
            else:
                j += 1
            toks.append(Tok("cmd", src[i:j], i, j))
            i = j
        elif c == "{":
            toks.append(Tok("lbrace", c, i, i + 1)); i += 1
        elif c == "}":
            toks.append(Tok("rbrace", c, i, i + 1)); i += 1
        elif c == "^":
            toks.append(Tok("sup", c, i, i + 1)); i += 1
        elif c == "_":
            toks.append(Tok("sub", c, i, i + 1)); i += 1
        elif c == "'":
            toks.append(Tok("prime", c, i, i + 1)); i += 1
        elif c == "&":
            toks.append(Tok("amp", c, i, i + 1)); i += 1
        elif c == "%":
            j = src.find("\n", i)
            j = n if j < 0 else j
            toks.append(Tok("comment", src[i:j], i, j)); i = j
        elif c.isspace():
            j = i
            while j < n and src[j].isspace():
                j += 1
            toks.append(Tok("ws", src[i:j], i, j)); i = j
        else:
            toks.append(Tok("char", c, i, i + 1)); i += 1
    toks.append(Tok("eof", "", n, n))
    return toks


# --------------------------------------------------------------------------- parser

class _Parser:
    def __init__(self, src: str, macros: dict[str, Macro] | None = None):
        self.src = src
        self.toks = _lex(src)
        self.i = 0
        # user macros (document and site): only their arity matters to the parser
        self.macros: dict[str, Macro] = dict(macros or {})

    # -- token helpers
    def peek(self, skip_ws: bool = False) -> Tok:
        j = self.i
        if skip_ws:
            while self.toks[j].kind in ("ws", "comment"):
                j += 1
        return self.toks[j]

    def next(self) -> Tok:
        t = self.toks[self.i]
        self.i += 1
        return t

    def skip_ws(self) -> None:
        while self.toks[self.i].kind in ("ws", "comment"):
            self.i += 1

    # -- grammar
    def parse(self) -> Node:
        body = self.parse_seq(stop=())
        t = self.peek()
        if t.kind != "eof":
            raise TexParseError(f"unexpected {t.text!r}", t.start)
        return Node("seq", 0, len(self.src), children=body)

    def parse_seq(self, stop: tuple[str, ...]) -> list[Node]:
        """Parse until eof, an unmatched ``}``, or a command in ``stop`` (not consumed)."""
        out: list[Node] = []
        while True:
            t = self.peek()
            if t.kind == "eof" or t.kind == "rbrace":
                return out
            if t.kind == "cmd" and t.text in stop:
                return out
            node = self.parse_primary(stop)
            if node is None:
                continue
            node = self.parse_postfix(node)
            out.append(node)

    def parse_primary(self, stop: tuple[str, ...]) -> Node | None:
        t = self.next()
        k = t.kind
        if k in ("ws", "comment"):
            return Node("space", t.start, t.end, text=t.text)
        if k == "amp":
            return Node("atom", t.start, t.end, text="&")
        if k == "lbrace":
            body = self.parse_seq(stop=())
            close = self.next()
            if close.kind != "rbrace":
                raise TexParseError("unclosed {", t.start)
            return Node("group", t.start, close.end, children=body)
        if k in ("sup", "sub"):
            # script with no base: KaTeX allows it (empty base)
            empty = Node("group", t.start, t.start, children=[])
            self.i -= 1
            return empty
        if k == "prime":
            return Node("atom", t.start, t.end, text="'")
        if k == "char":
            return Node("atom", t.start, t.end, text=t.text)
        if k == "cmd":
            return self.parse_command(t, stop)
        raise TexParseError(f"unexpected token {t.text!r}", t.start)

    def parse_command(self, t: Tok, stop: tuple[str, ...]) -> Node:
        name = t.text
        if name == "\\begin":
            env = self.read_raw_group()
            body = self.parse_env_body(env, t.start)
            return body
        if name == "\\end":
            raise TexParseError("unmatched \\end", t.start)
        if name == "\\left":
            ld = self.read_delim()
            body = self.parse_seq(stop=("\\right",))
            r = self.next()
            if r.kind != "cmd" or r.text != "\\right":
                raise TexParseError("\\left without \\right", t.start)
            rd = self.read_delim()
            return Node("leftright", t.start, rd.end, children=body, name=f"{ld.text}|{rd.text}")
        if name == "\\right":
            raise TexParseError("unmatched \\right", t.start)
        if name in DEF_CMDS:
            return self.parse_definition(t)
        m = self.macros.get(name)
        if m is not None and m.supported:
            if m.nargs == 0:
                return Node("atom", t.start, t.end, text=name, name=name)
            opt = None
            if m.default is not None:
                p = self.peek(skip_ws=True)
                if p.kind == "char" and p.text == "[":
                    self.skip_ws()
                    opt = self.read_bracket_opt()
            args = [self.parse_arg(name) for _ in range(m.nargs - (m.default is not None))]
            end = args[-1].end if args else (opt.end if opt is not None else t.end)
            return Node("cmd", t.start, end, name=name, args=args, opt=opt)
        if name in DELIM_SIZERS or name == "\\middle":
            d = self.read_delim()
            return Node("atom", t.start, d.end, text=f"{name}{d.text}", name=name)
        if name in SPACING_CMDS:
            return Node("space", t.start, t.end, text=name)
        if name in ONE_ARG or name in TWO_ARG:
            opt = None
            if name in OPT_ARG:
                p = self.peek(skip_ws=True)
                if p.kind == "char" and p.text == "[":
                    self.skip_ws()
                    opt = self.read_bracket_opt()
            nargs = 2 if name in TWO_ARG else 1
            args = []
            for _ in range(nargs):
                raw = (name in TEXT_CMDS or name in RAW_ONLY_ARG
                       or (name in RAW_FIRST_ARG and not args))
                args.append(self.read_raw_group(as_node=True) if raw else self.parse_arg(name))
            end = args[-1].end if args else t.end
            return Node("cmd", t.start, end, name=name, args=args, opt=opt)
        return Node("atom", t.start, t.end, text=name, name=name)

    def parse_definition(self, t: Tok) -> Node:
        """``\\newcommand{\\R}[n][default]{body}``, ``\\def\\R#1{body}``, ``\\let\\a=\\b`` …

        The name and body become *raw* argument nodes, so nothing inside a definition is mined
        or wrapped; ``text`` holds the raw parameter spec between them. The macro is registered
        for the rest of this span (later spans get it from the catalogue's macro table).
        """
        cmd = t.text
        self.skip_ws()
        star = False
        p = self.peek()
        if p.kind == "char" and p.text == "*":
            self.next()
            star = True
            self.skip_ws()
        p = self.peek()
        if p.kind == "lbrace":
            name_node = self.read_raw_group(as_node=True)
        elif p.kind == "cmd":
            self.next()
            name_node = Node("group", p.start, p.end, text=p.text, name="raw")
        else:
            raise TexParseError(f"{cmd} without a macro name", p.start)
        if cmd == "\\let":
            self.skip_ws()
            p = self.peek()
            if p.kind == "char" and p.text == "=":
                self.next()
                self.skip_ws()
            v = self.next()
            if v.kind not in ("cmd", "char"):
                raise TexParseError("\\let without a target", v.start)
            body = Node("group", v.start, v.end, text=v.text, name="raw")
            spec = ""
        else:
            spec_start = self.peek().start
            while True:
                p = self.peek()
                if p.kind == "lbrace":
                    break
                if p.kind in ("eof", "rbrace"):
                    raise TexParseError(f"{cmd} without a body", p.start)
                self.next()
                if p.kind == "char" and p.text == "[":
                    depth = 0
                    while True:
                        u = self.next()
                        if u.kind == "eof":
                            raise TexParseError("unclosed [", p.start)
                        depth += (u.kind == "lbrace") - (u.kind == "rbrace")
                        if depth == 0 and u.kind == "char" and u.text == "]":
                            break
            spec = ("*" if star else "") + self.src[spec_start:self.peek().start]
            body = self.read_raw_group(as_node=True)
        mac = from_definition(cmd, name_node.text, spec, body.text)
        if mac is not None:
            define(self.macros, mac)
        return Node("cmd", t.start, body.end, name=cmd, args=[name_node, body], text=spec)

    def parse_env_body(self, env: str, start: int) -> Node:
        # Environments accepting an optional [t|b|c|l|r] alignment spec
        if env in (
            "array", "subarray", "darray", "aligned", "gathered", "alignedat",
            "pmatrix*", "bmatrix*", "Bmatrix*", "vmatrix*", "Vmatrix*", "matrix*", "smallmatrix*",
        ):
            p = self.peek(skip_ws=True)
            if p.kind == "char" and p.text == "[":
                self.skip_ws()
                self.read_bracket_opt()
        # Environments requiring a mandatory {colspec} or {ncols} group
        if env in (
            "array", "subarray", "darray", "alignat", "alignat*", "alignedat",
            "xalignat", "xalignat*", "xxalignat",
        ):
            self.skip_ws()
            self.read_raw_group()
        body = self.parse_seq(stop=("\\end",))
        e = self.next()
        if e.kind != "cmd" or e.text != "\\end":
            raise TexParseError(f"unclosed environment {env!r}", start)
        name = self.read_raw_group()
        if name != env:
            raise TexParseError(f"\\begin{{{env}}} closed by \\end{{{name}}}", e.start)
        return Node("env", start, self.toks[self.i - 1].end, name=env, children=body)

    def parse_arg(self, owner: str) -> Node:
        """One macro argument: a ``{group}``, a single token, or a command (with its args)."""
        self.skip_ws()
        t = self.peek()
        if t.kind == "lbrace":
            return self.parse_primary(stop=())  # type: ignore[return-value]
        if t.kind in ("eof", "rbrace"):
            raise TexParseError(f"missing argument for {owner}", t.start)
        if t.kind in ("sup", "sub"):
            raise TexParseError(f"script cannot be an argument of {owner}", t.start)
        node = self.parse_primary(stop=())
        assert node is not None
        return node

    def read_raw_group(self, as_node: bool = False):
        self.skip_ws()
        t = self.next()
        if t.kind != "lbrace":
            if as_node and t.kind in ("char", "cmd"):
                return Node("group", t.start, t.end, text=t.text, name="raw")
            raise TexParseError("expected {", t.start)
        depth, start = 1, t.end
        while depth:
            u = self.next()
            if u.kind == "eof":
                raise TexParseError("unclosed {", t.start)
            if u.kind == "lbrace":
                depth += 1
            elif u.kind == "rbrace":
                depth -= 1
        raw = self.src[start:u.start]
        if as_node:
            return Node("group", t.start, u.end, text=raw, name="raw")
        return raw.strip()

    def read_bracket_opt(self) -> Node:
        t = self.next()  # '['
        body_start = t.end
        nodes: list[Node] = []
        while True:
            p = self.peek()
            if p.kind == "eof":
                raise TexParseError("unclosed [", t.start)
            if p.kind == "char" and p.text == "]":
                self.next()
                return Node("group", t.start, p.end, children=nodes, name="opt", text=self.src[body_start:p.start])
            node = self.parse_primary(stop=())
            if node is not None:
                nodes.append(self.parse_postfix(node))

    def read_delim(self) -> Tok:
        self.skip_ws()
        t = self.next()
        if t.kind in ("char", "cmd"):
            return t
        raise TexParseError("expected delimiter", t.start)

    def parse_postfix(self, base: Node) -> Node:
        if base.kind == "space":
            return base
        sub = sup = None
        primes = 0
        end = base.end
        while True:
            # TeX allows whitespace before ^/_
            j = self.i
            while self.toks[j].kind in ("ws", "comment"):
                j += 1
            t = self.toks[j]
            if t.kind == "prime" and sup is None:
                self.i = j + 1
                primes += 1
                end = t.end
                continue
            if t.kind == "sub":
                if sub is not None:
                    raise TexParseError("double subscript", t.start)
                self.i = j + 1
                sub = self.parse_arg("_")
                end = sub.end
                continue
            if t.kind == "sup":
                if sup is not None:
                    raise TexParseError("double superscript", t.start)
                self.i = j + 1
                sup = self.parse_arg("^")
                end = sup.end
                continue
            break
        if sub is None and sup is None and primes == 0:
            return base
        return Node("scripts", base.start, end, base=base, sub=sub, sup=sup, primes=primes)


def parse(src: str, macros: dict[str, Macro] | None = None) -> Node:
    """Parse TeX math source into a :class:`Node` tree (kind ``seq``).

    ``macros`` (see :mod:`texmine.macros`) gives user macros their arity, so ``\\abs{x}`` is
    a command with one math argument rather than an opaque atom followed by a group.
    """
    return _Parser(src, macros).parse()


def definitions(tree: Node) -> list[Macro]:
    """Macros defined anywhere in ``tree``, in source order."""
    out = []
    for n, _ in walk(tree):
        if n.kind == "cmd" and n.name in DEF_CMDS and len(n.args) == 2:
            m = from_definition(n.name, n.args[0].text, n.text, n.args[1].text)
            if m is not None:
                out.append(m)
    return out


# --------------------------------------------------------------------------- utilities

def walk(node: Node, depth: int = 0) -> Iterator[tuple[Node, int]]:
    """Pre-order traversal yielding ``(node, depth)``."""
    yield node, depth
    for c in node.children:
        yield from walk(c, depth + 1)
    if node.opt is not None:
        yield from walk(node.opt, depth + 1)
    for a in node.args:
        yield from walk(a, depth + 1)
    for part in (node.base, node.sub, node.sup):
        if part is not None:
            yield from walk(part, depth + 1)


def _join(parts: list[str]) -> str:
    out = ""
    for p in parts:
        if not p:
            continue
        # a control word followed by a letter needs a separating space
        if out and p[0].isalpha():
            k = len(out) - 1
            while k >= 0 and out[k].isalpha():
                k -= 1
            if k >= 0 and out[k] == "\\" and k < len(out) - 1:
                out += " "
        out += p
    return out


def canon(node: Node | None, src: str | None = None) -> str:
    """Canonical TeX for a node: whitespace-insensitive, scripts always braced.

    ``x_i``, ``x_{i}`` and ``x _ { i }`` all canonicalise to ``x_{i}``. Used as the
    identity key for symbols/variants, never written back into documents.
    """
    if node is None:
        return ""
    k = node.kind
    if k == "space":
        return ""
    if k == "atom":
        return node.text
    if k in ("seq",):
        return _join([canon(c) for c in node.children])
    if k == "group":
        if node.name == "raw":
            return "{" + " ".join(node.text.split()) + "}"
        inner = _join([canon(c) for c in node.children])
        return "{" + inner + "}"
    if k == "cmd":
        s = node.name
        if node.opt is not None:
            s += "[" + _join([canon(c) for c in node.opt.children]) + "]"
        for a in node.args:
            c = canon(a)
            s += c if c.startswith("{") else "{" + c + "}"
        return s
    if k == "scripts":
        s = canon(node.base)
        s += "'" * node.primes
        if node.sub is not None:
            s += "_" + _brace(canon(node.sub))
        if node.sup is not None:
            s += "^" + _brace(canon(node.sup))
        return s
    if k == "env":
        return f"\\begin{{{node.name}}}" + _join([canon(c) for c in node.children]) + f"\\end{{{node.name}}}"
    if k == "leftright":
        ld, rd = node.name.split("|", 1)
        return "\\left" + ld + _join([canon(c) for c in node.children]) + "\\right" + rd
    return node.text


def _brace(s: str) -> str:
    if s.startswith("{") and _matching_close(s, 0) == len(s) - 1:
        return s
    return "{" + s + "}"


def _matching_close(s: str, i: int) -> int:
    depth = 0
    j = i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1
