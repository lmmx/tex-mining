"""Core data structures and JSON/JSONL serialization helpers for tex-mining."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def stable_hash(*parts: str, length: int = 12) -> str:
    """Return a deterministic short SHA-256 hex digest over string parts."""
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()[:length]


@dataclass
class SectionInfo:
    """A structural heading/section in a document."""

    section_id: str
    title: str
    level: int
    heading_path: list[str]
    start: int
    end: int
    line_start: int
    line_end: int


@dataclass
class ParagraphInfo:
    """A paragraph block in a document with exact character/line spans."""

    para_id: str
    para_index: int
    section_id: str
    heading_path: list[str]
    start: int
    end: int
    line_start: int
    line_end: int
    word_count: int
    text: str
    math_ids: list[str] = field(default_factory=list)


@dataclass
class MathSpan:
    """A single TeX/KaTeX math fragment extracted from a document."""

    expr_id: str
    raw_tex: str
    delimiter: str  # e.g. "$", "$$", "\\(", "\\[", "env:align", "html:katex"
    display: bool
    start: int  # start offset of full span (including delimiters) in source document
    end: int  # end offset of full span (including delimiters) in source document
    inner_start: int  # start offset of raw_tex in source document
    inner_end: int  # end offset of raw_tex in source document
    line_start: int
    line_end: int
    section_id: str
    heading_path: list[str]
    para_id: str
    para_index: int
    content_hash: str = ""

    def __post_init__(self) -> None:
        if not self.content_hash:
            self.content_hash = stable_hash(self.raw_tex, "display" if self.display else "inline")


@dataclass
class SubExpressionSpan:
    """A hierarchical sub-expression span inside a single MathSpan."""

    span_id: str
    expr_id: str
    parent_span_id: str | None
    kind: str  # equation, row, clause, lhs, rhs, fraction, big_op, call, delimited, script, symbol
    tex: str
    start: int  # offset relative to MathSpan.raw_tex
    end: int  # offset relative to MathSpan.raw_tex
    depth: int
    symbol_ids: list[str] = field(default_factory=list)


@dataclass
class SymbolOccurrence:
    """A single occurrence of a mathematical symbol inside a MathSpan."""

    symbol_id: str
    expr_id: str
    tex: str
    start: int  # offset relative to MathSpan.raw_tex
    end: int  # offset relative to MathSpan.raw_tex
    para_id: str
    para_index: int
    section_id: str
    display: bool
    is_bound: bool = False
    definition_cue_score: float = 0.0
    definition_cues: list[str] = field(default_factory=list)


@dataclass
class SymbolRecord:
    """Canonical catalog entry for a mined mathematical symbol across a document."""

    symbol_id: str
    canonical_tex: str
    base_symbol: str | None  # e.g. "x" for "x_0" or "\\hat{x}"
    family: str  # latin, greek, calligraphic, blackboard, bold, operator, compound, macro, other
    macro_expansion: str | None
    occurrence_count: int
    display_count: int
    inline_count: int
    bound_count: int
    free_count: int
    only_bound: bool
    first_para_index: int
    last_para_index: int
    max_recall_gap_paras: int
    sections_present: list[str]
    first_occurrence_expr_id: str
    best_definition_expr_id: str | None
    best_definition_para_id: str | None
    best_definition_score: float
    cooccurring_symbols: list[str]
    overloading_suspect: bool = False
    overloading_reasons: list[str] = field(default_factory=list)
    occurrences: list[SymbolOccurrence] = field(default_factory=list)


@dataclass
class ExpressionRecord:
    """Enriched expression record with AST complexity, sub-spans, and constituent symbols."""

    expr_id: str
    raw_tex: str
    display: bool
    delimiter: str
    start: int
    end: int
    inner_start: int
    inner_end: int
    line_start: int
    line_end: int
    section_id: str
    heading_path: list[str]
    para_id: str
    para_index: int
    ast_node_count: int
    ast_max_depth: int
    complexity_score: float
    is_trivial_single_symbol: bool
    symbol_ids: list[str]
    bound_symbol_ids: list[str]
    sub_spans: list[SubExpressionSpan]
    content_hash: str


@dataclass
class DocumentCatalog:
    """Full deterministic mining output for a document."""

    schema_version: str
    source_path: str
    source_format: str  # markdown, html, latex
    source_sha256: str
    total_words: int
    macros: dict[str, str]
    sections: list[SectionInfo]
    paragraphs: list[ParagraphInfo]
    expressions: list[ExpressionRecord]
    symbols: list[SymbolRecord]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass
class AnchorCandidate:
    """A deterministic readability-bottleneck anchor candidate for marginalia/asides."""

    anchor_id: str
    para_id: str
    para_index: int
    section_id: str
    heading_path: list[str]
    line_start: int
    line_end: int
    score: float
    signals: list[str]
    suggested_aside_kinds: list[str]
    recalled_symbols: list[dict[str, Any]] = field(default_factory=list)
    novel_symbols: list[str] = field(default_factory=list)
    expr_ids: list[str] = field(default_factory=list)
    excerpt: str = ""


@dataclass
class WorkPacket:
    """An agent-ready annotation task packet (batched or contextually isolated)."""

    packet_id: str
    packet_type: str  # symbol_batch, symbol_isolated, expression_isolated, aside_triage, aside_isolated
    isolated: bool
    isolation_reason: str | None
    content_hash: str
    target_ids: list[str]
    estimated_chars: int
    payload: dict[str, Any]


@dataclass
class SymbolAnnotation:
    """LLM-generated annotation for a canonical mathematical symbol."""

    kind: str  # always "symbol"
    symbol_id: str
    canonical_tex: str
    short_gloss: str  # concise tooltip gloss (~5-25 words)
    global_role: str  # 1-2 sentences explaining global significance across the document
    domain_or_type: str = ""  # e.g. "finite state set", "scalar probability", "linear operator"
    first_defined_hint: str = ""  # human-readable pointer e.g. "Section 2 (Formal Model)"
    single_meaning_confirmed: bool = True
    scope_overrides: list[dict[str, str]] = field(default_factory=list)
    content_hash: str = ""


@dataclass
class ExpressionAnnotation:
    """LLM-generated annotation for a compound mathematical expression/equation."""

    kind: str  # always "expression"
    expr_id: str
    short_gloss: str  # concise one-line summary of what the expression states/computes
    global_role: str  # why this equation matters in the overall argument
    sub_span_glosses: dict[str, str] = field(default_factory=dict)  # span_id -> short gloss
    local_symbol_notes: dict[str, str] = field(default_factory=dict)  # symbol_id -> local twist
    content_hash: str = ""


@dataclass
class MarginaliaAside:
    """LLM-generated contextual marginalia or inline block aside."""

    kind: str  # always "aside"
    aside_id: str
    anchor_id: str
    para_id: str
    aside_type: str  # intuition, formal-unpack, recall, bridge, historical, caveat
    title: str
    body: str
    placement: str = "margin"  # margin | inline | collapsible
    referenced_symbols: list[str] = field(default_factory=list)
    content_hash: str = ""


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read a JSONL file, skipping blank lines."""
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {lineno} of {path}: {exc}") from exc
    return records


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """Write a list of dicts as UTF-8 JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
