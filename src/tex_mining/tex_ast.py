"""Pure-Python TeX/KaTeX math lexer, AST parser, and sub-expression decomposer.

Zero runtime dependencies. Preserves exact character offsets [start, end)
relative to `raw_tex` on every AST node so downstream symbol mining and
KaTeX `\\htmlData` sub-span instrumentation remain exact and idempotent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- TeX command classification tables ---

GREEK_LETTERS = frozenset(
    {
        "\\alpha", "\\beta", "\\gamma", "\\delta", "\\epsilon", "\\varepsilon",
        "\\zeta", "\\eta", "\\theta", "\\vartheta", "\\iota", "\\kappa", "\\varkappa",
        "\\lambda", "\\mu", "\\nu", "\\xi", "\\pi", "\\varpi", "\\rho", "\\varrho",
        "\\sigma", "\\varsigma", "\\tau", "\\upsilon", "\\phi", "\\varphi", "\\chi",
        "\\psi", "\\omega",
        "\\Gamma", "\\Delta", "\\Theta", "\\Lambda", "\\Xi", "\\Pi", "\\Sigma",
        "\\Upsilon", "\\Phi", "\\Psi", "\\Omega",
        "\\aleph", "\\beth", "\\gimel", "\\daleth", "\\hbar", "\\ell", "\\wp",
        "\\Re", "\\Im", "\\nabla", "\\partial", "\\infty", "\\emptyset", "\\varnothing",
    }
)

FONT_COMMANDS = frozenset(
    {
        "\\mathcal", "\\mathbb", "\\mathfrak", "\\mathbf", "\\mathrm", "\\mathit",
        "\\mathsf", "\\mathtt", "\\boldsymbol", "\\bm", "\\mathscr", "\\Bbb",
        "\\operatorname", "\\operatorname*", "\\text", "\\textbf", "\\textit",
        "\\textrm", "\\textsf",
    }
)

ACCENT_COMMANDS = frozenset(
    {
        "\\hat", "\\widehat", "\\bar", "\\overline", "\\tilde", "\\widetilde",
        "\\vec", "\\dot", "\\ddot", "\\dddot", "\\acute", "\\grave", "\\breve",
        "\\check", "\\underline", "\\overleftarrow", "\\overrightarrow",
    }
)

BIG_OPERATORS = frozenset(
    {
        "\\sum", "\\prod", "\\coprod", "\\int", "\\iint", "\\iiint", "\\oint",
        "\\bigcup", "\\bigcap", "\\bigoplus", "\\bigotimes", "\\bigvee", "\\bigwedge",
        "\\bigsqcup", "\\biguplus", "\\lim", "\\limsup", "\\liminf", "\\sup", "\\inf",
        "\\max", "\\min", "\\arg", "\\argmin", "\\argmax",
    }
)

QUANTIFIERS = frozenset({"\\forall", "\\exists", "\\nexists"})

RELATION_COMMANDS = frozenset(
    {
        "\\eq", "\\equiv", "\\approx", "\\cong", "\\sim", "\\simeq", "\\propto",
        "\\neq", "\\ne", "\\le", "\\leq", "\\ge", "\\geq", "\\ll", "\\gg",
        "\\prec", "\\succ", "\\preceq", "\\succeq", "\\subset", "\\supset",
        "\\subseteq", "\\supseteq", "\\in", "\\notin", "\\ni", "\\vdash",
        "\\models", "\\perp", "\\parallel", "\\triangleq", "\\coloneqq",
        "\\eqqcolon", "\\to", "\\rightarrow", "\\leftarrow", "\\leftrightarrow",
        "\\Rightarrow", "\\Leftarrow", "\\Leftrightarrow", "\\mapsto", "\\longmapsto",
        "\\implies", "\\iff", "\\hookrightarrow", "\\twoheadrightarrow", "\\xrightarrow",
        "\\xleftarrow",
    }
)

BINARY_COMMANDS = frozenset(
    {
        "\\pm", "\\mp", "\\times", "\\div", "\\cdot", "\\ast", "\\star", "\\circ",
        "\\bullet", "\\oplus", "\\ominus", "\\otimes", "\\oslash", "\\odot",
        "\\cup", "\\cap", "\\setminus", "\\wedge", "\\vee", "\\land", "\\lor",
        "\\triangle", "\\diamond", "\\wr", "\\amalg",
    }
)

STANDARD_FUNCTIONS = frozenset(
    {
        "\\sin", "\\cos", "\\tan", "\\cot", "\\sec", "\\csc",
        "\\arcsin", "\\arccos", "\\arctan", "\\sinh", "\\cosh", "\\tanh",
        "\\exp", "\\log", "\\ln", "\\lg", "\\det", "\\dim", "\\ker", "\\hom",
        "\\deg", "\\gcd", "\\Pr", "\\mod", "\\bmod", "\\pmod",
    }
)

SPACING_OR_STYLE_COMMANDS = frozenset(
    {
        "\\,", "\\;", "\\:", "\\!", "\\ ", "\\quad", "\\qquad", "\\enspace",
        "\\thinspace", "\\medspace", "\\thickspace", "\\hfill", "\\newline",
        "\\\\", "\\displaystyle", "\\textstyle", "\\scriptstyle", "\\scriptscriptstyle",
        "\\limits", "\\nolimits", "\\notag", "\\nonumber", "\\label", "\\tag",
        "\\phantom", "\\hphantom", "\\vphantom", "\\strut", "\\mathstrut",
        "\\big", "\\Big", "\\bigg", "\\Bigg", "\\bigl", "\\bigr", "\\Bigl", "\\Bigr",
        "\\biggl", "\\biggr", "\\Biggl", "\\Biggr", "\\middle",
        "\\dots", "\\ldots", "\\cdots", "\\vdots", "\\ddots",
    }
)

TWO_ARG_COMMANDS = frozenset(
    {
        "\\frac", "\\dfrac", "\\tfrac", "\\cfrac", "\\binom", "\\dbinom", "\\tbinom",
        "\\overset", "\\underset", "\\stackrel", "\\color", "\\textcolor",
    }
)

KATEX_HTML_WRAPPERS = frozenset({"\\htmlData", "\\htmlClass", "\\htmlId", "\\htmlStyle"})

RELATION_CHARS = frozenset({"=", "<", ">"})
BINARY_CHARS = frozenset({"+", "-", "*", "/"})
PUNCT_CHARS = frozenset({",", ";", ":", "!", "?"})
LEFT_DELIMS = frozenset({"(", "[", "\\{", "\\langle", "\\lfloor", "\\lceil", "\\lvert", "\\lVert"})
RIGHT_DELIMS = frozenset({")", "]", "\\}", "\\rangle", "\\rfloor", "\\rceil", "\\rvert", "\\rVert"})


@dataclass
class Token:
    kind: str  # COMMAND, LBRACE, RBRACE, CARET, UNDERSCORE, AMP, LETTER, DIGIT, OP, WS
    value: str
    start: int
    end: int


@dataclass
class AstNode:
    kind: str
    start: int
    end: int
    raw: str
    value: str = ""
    children: list[AstNode] = field(default_factory=list)
    meta: dict[str, object] = field(default_factory=dict)


def tokenize_tex(tex: str) -> list[Token]:
    """Tokenize a TeX math string while preserving exact [start, end) character offsets."""
    tokens: list[Token] = []
    n = len(tex)
    i = 0
    while i < n:
        ch = tex[i]
        if ch.isspace():
            j = i + 1
            while j < n and tex[j].isspace():
                j += 1
            tokens.append(Token("WS", tex[i:j], i, j))
            i = j
        elif ch == "\\":
            if i + 1 < n and tex[i + 1].isalpha():
                j = i + 2
                while j < n and tex[j].isalpha():
                    j += 1
                # Handle starred operator variants like \operatorname*
                if j < n and tex[j] == "*" and tex[i:j] in {"\\operatorname", "\\xrightarrow"}:
                    j += 1
                tokens.append(Token("COMMAND", tex[i:j], i, j))
                i = j
            elif i + 1 < n:
                tokens.append(Token("COMMAND", tex[i : i + 2], i, i + 2))
                i += 2
            else:
                tokens.append(Token("OP", ch, i, i + 1))
                i += 1
        elif ch == "{":
            tokens.append(Token("LBRACE", ch, i, i + 1))
            i += 1
        elif ch == "}":
            tokens.append(Token("RBRACE", ch, i, i + 1))
            i += 1
        elif ch == "^":
            tokens.append(Token("CARET", ch, i, i + 1))
            i += 1
        elif ch == "_":
            tokens.append(Token("UNDERSCORE", ch, i, i + 1))
            i += 1
        elif ch == "&":
            tokens.append(Token("AMP", ch, i, i + 1))
            i += 1
        elif ch.isalpha():
            tokens.append(Token("LETTER", ch, i, i + 1))
            i += 1
        elif ch.isdigit():
            j = i + 1
            while j < n and tex[j].isdigit():
                j += 1
            if j + 1 < n and tex[j] == "." and tex[j + 1].isdigit():
                j += 2
                while j < n and tex[j].isdigit():
                    j += 1
            tokens.append(Token("DIGIT", tex[i:j], i, j))
            i = j
        else:
            tokens.append(Token("OP", ch, i, i + 1))
            i += 1
    return tokens


class _TexParser:
    """Recursive-descent TeX math AST parser with exact offsets."""

    def __init__(self, tex: str, tokens: list[Token]) -> None:
        self.tex = tex
        self.tokens = [t for t in tokens if t.kind != "WS"]
        self.pos = 0

    def peek(self, offset: int = 0) -> Token | None:
        idx = self.pos + offset
        return self.tokens[idx] if 0 <= idx < len(self.tokens) else None

    def consume(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> AstNode:
        nodes = self._parse_sequence(stop_kinds=set())
        start = nodes[0].start if nodes else 0
        end = nodes[-1].end if nodes else len(self.tex)
        return AstNode("sequence", start, end, self.tex[start:end], children=nodes)

    def _parse_sequence(
        self,
        stop_kinds: set[str],
        stop_commands: set[str] | None = None,
    ) -> list[AstNode]:
        items: list[AstNode] = []
        stop_cmds = stop_commands or set()
        while self.pos < len(self.tokens):
            tok = self.peek()
            assert tok is not None
            if tok.kind in stop_kinds:
                break
            if tok.kind == "COMMAND" and tok.value in stop_cmds:
                break
            node = self._parse_atom_with_scripts()
            if node is not None:
                items.append(node)
        return items

    def _parse_atom_with_scripts(self) -> AstNode | None:
        base = self._parse_primary()
        if base is None:
            return None

        # Attach trailing primes (' '') directly to symbols/scripts
        prime_end = base.end
        primes = ""
        while (tok := self.peek()) is not None and tok.kind == "OP" and tok.value == "'":
            ptok = self.consume()
            primes += "'"
            prime_end = ptok.end
        if primes:
            base = AstNode(
                kind=base.kind if base.kind == "symbol" else "primed",
                start=base.start,
                end=prime_end,
                raw=self.tex[base.start:prime_end],
                value=base.value + primes if base.value else self.tex[base.start:prime_end],
                children=base.children,
                meta={**base.meta, "primes": primes, "unprimed_base": base.value or base.raw},
            )

        # Attach optional subscript / superscript (in either order: x_i^2 or x^2_i)
        sub: AstNode | None = None
        sup: AstNode | None = None
        while (tok := self.peek()) is not None and tok.kind in {"UNDERSCORE", "CARET"}:
            kind_tok = self.consume()
            arg = self._parse_script_arg()
            if arg is None:
                break
            if kind_tok.kind == "UNDERSCORE":
                sub = arg
            else:
                sup = arg

        if sub is not None or sup is not None:
            end_pos = max(
                base.end,
                sub.end if sub else base.end,
                sup.end if sup else base.end,
            )
            children = [c for c in (base, sub, sup) if c is not None]
            return AstNode(
                kind="script",
                start=base.start,
                end=end_pos,
                raw=self.tex[base.start:end_pos],
                value=self.tex[base.start:end_pos],
                children=children,
                meta={
                    "base": base,
                    "sub": sub,
                    "sup": sup,
                },
            )
        return base

    def _parse_script_arg(self) -> AstNode | None:
        tok = self.peek()
        if tok is None or tok.kind == "RBRACE":
            return None
        return self._parse_primary()

    def _parse_optional_bracket_arg(self) -> AstNode | None:
        tok = self.peek()
        if tok is None or tok.kind != "OP" or tok.value != "[":
            return None
        open_tok = self.consume()
        children: list[AstNode] = []
        while (cur := self.peek()) is not None:
            if cur.kind == "OP" and cur.value == "]":
                close_tok = self.consume()
                return AstNode(
                    "opt_arg",
                    open_tok.start,
                    close_tok.end,
                    self.tex[open_tok.start : close_tok.end],
                    children=children,
                )
            child = self._parse_atom_with_scripts()
            if child:
                children.append(child)
        end = children[-1].end if children else open_tok.end
        return AstNode("opt_arg", open_tok.start, end, self.tex[open_tok.start : end], children=children)

    def _parse_primary(self) -> AstNode | None:
        tok = self.peek()
        if tok is None:
            return None

        # Group { ... }
        if tok.kind == "LBRACE":
            open_tok = self.consume()
            children = self._parse_sequence(stop_kinds={"RBRACE"})
            close_tok = self.consume() if (self.peek() and self.peek().kind == "RBRACE") else None
            end = close_tok.end if close_tok else (children[-1].end if children else open_tok.end)
            return AstNode("group", open_tok.start, end, self.tex[open_tok.start : end], children=children)

        # Stray closing brace — consume safely
        if tok.kind == "RBRACE":
            self.consume()
            return None

        # Letter -> Latin symbol
        if tok.kind == "LETTER":
            self.consume()
            return AstNode(
                "symbol",
                tok.start,
                tok.end,
                tok.value,
                value=tok.value,
                meta={"family": "latin", "base_symbol": tok.value},
            )

        # Number
        if tok.kind == "DIGIT":
            self.consume()
            return AstNode("number", tok.start, tok.end, tok.value, value=tok.value)

        # Alignment tab &
        if tok.kind == "AMP":
            self.consume()
            return AstNode("operator", tok.start, tok.end, tok.value, value=tok.value, meta={"role": "align"})

        # Punctuation / Operators / Delimiters
        if tok.kind == "OP":
            self.consume()
            # Detect := as a single relation operator
            if tok.value == ":" and (nxt := self.peek()) is not None and nxt.kind == "OP" and nxt.value == "=":
                eq_tok = self.consume()
                return AstNode(
                    "operator",
                    tok.start,
                    eq_tok.end,
                    ":=",
                    value=":=",
                    meta={"role": "relation"},
                )
            if tok.value in RELATION_CHARS:
                role = "relation"
            elif tok.value in BINARY_CHARS:
                role = "binary"
            elif tok.value in PUNCT_CHARS:
                role = "punct"
            elif tok.value in LEFT_DELIMS or tok.value in RIGHT_DELIMS or tok.value == "|":
                role = "delimiter"
            else:
                role = "other"
            return AstNode("operator", tok.start, tok.end, tok.value, value=tok.value, meta={"role": role})

        # Command
        if tok.kind == "COMMAND":
            return self._parse_command()

        self.consume()
        return None

    def _parse_command(self) -> AstNode:
        tok = self.consume()
        cmd = tok.value

        # Environment: \begin{name} ... \end{name}
        if cmd == "\\begin":
            name_node = self._parse_primary()
            env_name = name_node.raw.strip("{}").strip() if name_node else ""
            body = self._parse_sequence(stop_kinds=set(), stop_commands={"\\end"})
            end_pos = body[-1].end if body else (name_node.end if name_node else tok.end)
            if (nxt := self.peek()) is not None and nxt.kind == "COMMAND" and nxt.value == "\\end":
                end_cmd = self.consume()
                end_name = self._parse_primary()
                end_pos = end_name.end if end_name else end_cmd.end
            return AstNode(
                "environment",
                tok.start,
                end_pos,
                self.tex[tok.start:end_pos],
                value=env_name,
                children=body,
                meta={"env": env_name},
            )

        # \left ... \right
        if cmd == "\\left":
            left_delim = self.consume() if self.peek() is not None else tok
            body = self._parse_sequence(stop_kinds=set(), stop_commands={"\\right"})
            end_pos = body[-1].end if body else left_delim.end
            right_val = ""
            if (nxt := self.peek()) is not None and nxt.kind == "COMMAND" and nxt.value == "\\right":
                r_cmd = self.consume()
                r_delim = self.consume() if self.peek() is not None else r_cmd
                end_pos = r_delim.end
                right_val = r_delim.value
            return AstNode(
                "delimited",
                tok.start,
                end_pos,
                self.tex[tok.start:end_pos],
                value=f"{left_delim.value}...{right_val}",
                children=body,
                meta={"left": left_delim.value, "right": right_val},
            )

        # Transparently unwrap KaTeX HTML macros (\htmlData{kv}{inner}, \htmlClass{cls}{inner}, etc.)
        if cmd in KATEX_HTML_WRAPPERS:
            meta_arg = self._parse_primary()
            inner_arg = self._parse_primary()
            end_pos = inner_arg.end if inner_arg else (meta_arg.end if meta_arg else tok.end)
            children = inner_arg.children if (inner_arg and inner_arg.kind == "group") else ([inner_arg] if inner_arg else [])
            return AstNode(
                "katex_html_wrapper",
                tok.start,
                end_pos,
                self.tex[tok.start:end_pos],
                value=cmd,
                children=children,
                meta={"attr": meta_arg.raw.strip("{}") if meta_arg else ""},
            )

        # Font / OperatorName / Text commands
        if cmd in FONT_COMMANDS:
            arg = self._parse_primary()
            end_pos = arg.end if arg else tok.end
            raw = self.tex[tok.start:end_pos]
            if cmd in {"\\text", "\\textbf", "\\textit", "\\textrm", "\\textsf"}:
                return AstNode("text", tok.start, end_pos, raw, value=arg.raw.strip("{}") if arg else "")
            family_map = {
                "\\mathcal": "calligraphic",
                "\\mathscr": "calligraphic",
                "\\mathbb": "blackboard",
                "\\Bbb": "blackboard",
                "\\mathfrak": "fraktur",
                "\\mathbf": "bold",
                "\\boldsymbol": "bold",
                "\\bm": "bold",
                "\\operatorname": "operator_name",
                "\\operatorname*": "operator_name",
            }
            fam = family_map.get(cmd, "styled")
            inner_clean = arg.raw.strip("{}").strip() if arg else ""
            # Only treat as a single symbol if the argument is simple (no operators/relations inside)
            is_simple = bool(inner_clean) and not any(op in inner_clean for op in ("=", "+", "-", ",", "\\frac", "\\sum"))
            if is_simple:
                return AstNode(
                    "symbol",
                    tok.start,
                    end_pos,
                    raw,
                    value=raw,
                    children=[arg] if arg else [],
                    meta={"family": fam, "base_symbol": inner_clean, "font_cmd": cmd},
                )
            return AstNode(
                "command_call",
                tok.start,
                end_pos,
                raw,
                value=cmd,
                children=[arg] if arg else [],
            )

        # Accent commands (\hat{x}, \bar{y}, \vec{v}, etc.)
        if cmd in ACCENT_COMMANDS:
            arg = self._parse_primary()
            end_pos = arg.end if arg else tok.end
            raw = self.tex[tok.start:end_pos]
            inner_clean = arg.raw.strip("{}").strip() if arg else ""
            is_simple = bool(inner_clean) and len(inner_clean) <= 20 and not any(
                op in inner_clean for op in ("=", "+", "-", "\\frac", "\\sum")
            )
            if is_simple:
                return AstNode(
                    "symbol",
                    tok.start,
                    end_pos,
                    raw,
                    value=raw,
                    children=[arg] if arg else [],
                    meta={"family": "accented", "base_symbol": inner_clean, "accent_cmd": cmd},
                )
            return AstNode("command_call", tok.start, end_pos, raw, value=cmd, children=[arg] if arg else [])

        # Two-argument structural commands (\frac, \binom, \overset, ...)
        if cmd in TWO_ARG_COMMANDS:
            arg1 = self._parse_primary()
            arg2 = self._parse_primary()
            end_pos = arg2.end if arg2 else (arg1.end if arg1 else tok.end)
            children = [c for c in (arg1, arg2) if c is not None]
            return AstNode("command_call", tok.start, end_pos, self.tex[tok.start:end_pos], value=cmd, children=children)

        # \sqrt[n]{x}
        if cmd == "\\sqrt":
            opt = self._parse_optional_bracket_arg()
            arg = self._parse_primary()
            end_pos = arg.end if arg else (opt.end if opt else tok.end)
            children = [c for c in (opt, arg) if c is not None]
            return AstNode("command_call", tok.start, end_pos, self.tex[tok.start:end_pos], value=cmd, children=children)

        # \xrightarrow[below]{above}
        if cmd in {"\\xrightarrow", "\\xleftarrow"}:
            opt = self._parse_optional_bracket_arg()
            arg = self._parse_primary()
            end_pos = arg.end if arg else (opt.end if opt else tok.end)
            children = [c for c in (opt, arg) if c is not None]
            return AstNode(
                "operator",
                tok.start,
                end_pos,
                self.tex[tok.start:end_pos],
                value=cmd,
                children=children,
                meta={"role": "relation"},
            )

        # Greek letters & special mathematical constants/symbols
        if cmd in GREEK_LETTERS:
            return AstNode(
                "symbol",
                tok.start,
                tok.end,
                cmd,
                value=cmd,
                meta={"family": "greek", "base_symbol": cmd},
            )

        if cmd in BIG_OPERATORS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "big_op"})

        if cmd in QUANTIFIERS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "quantifier"})

        if cmd in RELATION_COMMANDS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "relation"})

        if cmd in BINARY_COMMANDS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "binary"})

        if cmd in STANDARD_FUNCTIONS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "std_func"})

        if cmd in SPACING_OR_STYLE_COMMANDS:
            # Consume argument for \label{...}, \tag{...}, \phantom{...}
            if cmd in {"\\label", "\\tag", "\\phantom", "\\hphantom", "\\vphantom"}:
                arg = self._parse_primary()
                end_pos = arg.end if arg else tok.end
                return AstNode("spacing", tok.start, end_pos, self.tex[tok.start:end_pos], value=cmd)
            return AstNode("spacing", tok.start, tok.end, cmd, value=cmd)

        if cmd in LEFT_DELIMS or cmd in RIGHT_DELIMS:
            return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "delimiter"})

        # Unknown / custom macro command (e.g. \E, \R, \Prob) -> treat as macro symbol candidate!
        if len(cmd) >= 2 and cmd[1].isalpha():
            return AstNode(
                "symbol",
                tok.start,
                tok.end,
                cmd,
                value=cmd,
                meta={"family": "macro", "base_symbol": cmd},
            )

        return AstNode("operator", tok.start, tok.end, cmd, value=cmd, meta={"role": "other"})


def parse_tex_math(tex: str) -> AstNode:
    """Parse a TeX math string into a span-preserving AST."""
    tokens = tokenize_tex(tex)
    return _TexParser(tex, tokens).parse()


def strip_katex_html_wrappers(tex: str) -> str:
    """Idempotently strip tex-mining's \\htmlData{tex-...}{inner} wrappers from TeX."""
    # Iteratively unwrap inner content of \htmlData{tex-...}{...}
    out = tex
    pattern = re.compile(r"\\htmlData\{tex-(?:sym|span)=[^{}]*\}\{")
    while True:
        m = pattern.search(out)
        if not m:
            break
        brace_start = m.end() - 1
        depth = 0
        i = brace_start
        end_brace = -1
        while i < len(out):
            if out[i] == "{" and (i == 0 or out[i - 1] != "\\"):
                depth += 1
            elif out[i] == "}" and (i == 0 or out[i - 1] != "\\"):
                depth -= 1
                if depth == 0:
                    end_brace = i
                    break
            i += 1
        if end_brace == -1:
            break
        inner = out[brace_start + 1 : end_brace]
        out = out[: m.start()] + inner + out[end_brace + 1 :]
    return out


def normalize_tex_symbol(tex: str) -> str:
    """Canonicalize cosmetic whitespace and redundant braces in a TeX symbol string."""
    s = strip_katex_html_wrappers(tex).strip()
    s = re.sub(r"\s+", " ", s)
    # Normalize spaces inside braces: "{ x }" -> "{x}"
    s = re.sub(r"\{\s+", "{", s)
    s = re.sub(r"\s+\}", "}", s)
    # Normalize spaces around _ and ^
    s = re.sub(r"\s*([_^])\s*", r"\1", s)
    # Collapse single-char braced script: x_{i} -> x_i (keep multi-char braced: x_{ij})
    s = re.sub(r"([_^])\{([A-Za-z0-9])\}", r"\1\2", s)
    return s


def ast_stats(root: AstNode) -> tuple[int, int, float]:
    """Return (node_count, max_depth, complexity_score) for a TeX AST."""
    count = 0
    max_depth = 0
    weighted = 0.0

    def _walk(node: AstNode, depth: int) -> None:
        nonlocal count, max_depth, weighted
        if node.kind == "spacing":
            return
        count += 1
        if depth > max_depth:
            max_depth = depth
        if node.kind == "symbol":
            weighted += 1.0
        elif node.kind == "script":
            weighted += 0.8
        elif node.kind == "command_call":
            weighted += 2.0 if node.value in {"\\frac", "\\dfrac", "\\tfrac", "\\binom", "\\sqrt"} else 1.2
        elif node.kind == "operator":
            role = node.meta.get("role")
            if role in {"big_op", "quantifier"}:
                weighted += 2.2
            elif role == "relation":
                weighted += 1.2
            elif role == "binary":
                weighted += 0.6
        elif node.kind == "environment":
            weighted += 3.0
        for ch in node.children:
            _walk(ch, depth + 1)

    _walk(root, 0)
    return count, max_depth, round(weighted, 2)


def _flatten_meaningful_children(node: AstNode) -> list[AstNode]:
    """Unwrap single-node sequences/groups/katex wrappers to inspect top-level items."""
    if node.kind in {"sequence", "group", "katex_html_wrapper"}:
        out: list[AstNode] = []
        for ch in node.children:
            if ch.kind == "spacing" and ch.value != "\\\\":
                continue
            if ch.kind == "katex_html_wrapper":
                out.extend(_flatten_meaningful_children(ch))
            else:
                out.append(ch)
        return out
    return [node]


def extract_subexpression_spans(
    expr_id: str,
    tex: str,
    root: AstNode,
) -> list[dict[str, object]]:
    """Deterministically decompose a TeX AST into hierarchical explorable sub-spans.

    Returns a list of dicts with keys:
      span_id, parent_span_id, kind, tex, start, end, depth
    """
    spans: list[dict[str, object]] = []
    counter = 0

    def _add(parent: str | None, kind: str, start: int, end: int, depth: int) -> str:
        nonlocal counter
        # Trim surrounding whitespace from span bounds
        while start < end and tex[start].isspace():
            start += 1
        while end > start and tex[end - 1].isspace():
            end -= 1
        span_id = f"{expr_id}.s{counter}"
        counter += 1
        spans.append(
            {
                "span_id": span_id,
                "parent_span_id": parent,
                "kind": kind,
                "tex": tex[start:end],
                "start": start,
                "end": end,
                "depth": depth,
            }
        )
        return span_id

    root_id = _add(None, "equation", 0, len(tex), 0)

    def _split_by_rows(nodes: list[AstNode]) -> list[list[AstNode]]:
        rows: list[list[AstNode]] = [[]]
        for n in nodes:
            if n.kind == "spacing" and n.value == "\\\\":
                if rows[-1]:
                    rows.append([])
            else:
                rows[-1].append(n)
        return [r for r in rows if r]

    def _decompose_nodes(nodes: list[AstNode], parent_id: str, depth: int) -> None:
        if not nodes or depth > 3:
            return

        # If single environment node (align, cases, gather, etc.), split into rows
        if len(nodes) == 1 and nodes[0].kind == "environment":
            env_children = [
                ch
                for ch in nodes[0].children
                if not (ch.kind == "spacing" and ch.value != "\\\\")
            ]
            rows = _split_by_rows(env_children)
            if len(rows) > 1:
                for row in rows:
                    r_start, r_end = row[0].start, row[-1].end
                    row_id = _add(parent_id, "row", r_start, r_end, depth)
                    _decompose_nodes(row, row_id, depth + 1)
                return
            _decompose_nodes(env_children, parent_id, depth + 1)
            return

        # Check top-level relation splits (e.g. LHS = RHS, x \in S, f : A \to B)
        rel_indices = [
            idx
            for idx, n in enumerate(nodes)
            if n.kind == "operator" and n.meta.get("role") == "relation"
        ]
        if rel_indices and depth <= 2:
            # Split into clauses separated by relation operators
            prev = 0
            segments: list[list[AstNode]] = []
            for ridx in rel_indices:
                seg = [x for x in nodes[prev:ridx] if not (x.kind == "operator" and x.meta.get("role") == "align")]
                if seg:
                    segments.append(seg)
                prev = ridx + 1
            tail = [x for x in nodes[prev:] if not (x.kind == "operator" and x.meta.get("role") == "align")]
            if tail:
                segments.append(tail)
            if len(segments) >= 2:
                for seg_idx, seg in enumerate(segments):
                    kind = "lhs" if (len(segments) == 2 and seg_idx == 0) else ("rhs" if len(segments) == 2 else "clause")
                    s_start, s_end = seg[0].start, seg[-1].end
                    # Avoid duplicating exact parent span
                    if not (s_start == spans[0]["start"] and s_end == spans[0]["end"]):
                        seg_id = _add(parent_id, kind, s_start, s_end, depth)
                        _decompose_nodes(seg, seg_id, depth + 1)
                return

        # Otherwise look for notable compound sub-structures (fractions, big ops, delimited expressions)
        for idx, n in enumerate(nodes):
            if n.kind == "command_call" and n.value in {"\\frac", "\\dfrac", "\\tfrac", "\\binom", "\\sqrt"}:
                frac_id = _add(parent_id, "fraction" if "frac" in n.value else "command", n.start, n.end, depth)
                for ch in n.children:
                    _decompose_nodes(_flatten_meaningful_children(ch), frac_id, depth + 1)
            elif n.kind == "script":
                base = n.meta.get("base")
                if isinstance(base, AstNode) and base.kind == "operator" and base.meta.get("role") == "big_op":
                    # Capture big operator + its body up to next binary/relation/punct
                    end_idx = idx + 1
                    while end_idx < len(nodes):
                        cur = nodes[end_idx]
                        if cur.kind == "operator" and cur.meta.get("role") in {"relation", "punct"}:
                            break
                        end_idx += 1
                    span_end = nodes[end_idx - 1].end
                    if span_end > n.end:
                        _add(parent_id, "big_op", n.start, span_end, depth)
            elif n.kind == "delimited" and len(n.children) >= 3:
                del_id = _add(parent_id, "delimited", n.start, n.end, depth)
                _decompose_nodes(_flatten_meaningful_children(n), del_id, depth + 1)

    _decompose_nodes(_flatten_meaningful_children(root), root_id, 1)
    return spans
