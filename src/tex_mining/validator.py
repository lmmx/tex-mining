"""Deterministic QA, grounding, anti-tautology, and KaTeX-safety validator."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from tex_mining.schemas import DocumentCatalog

_VALID_ASIDE_TYPES = frozenset(
    {"intuition", "formal-unpack", "recall", "bridge", "historical", "caveat"}
)

_TAUTOLOGY_RE = re.compile(
    r"^(?:the\s+)?(?:symbol|variable|parameter|quantity|term)\s+`?\$?\\?[A-Za-z0-9_{}^]+\$?`?\.?$",
    re.IGNORECASE,
)


@dataclass
class ValidationIssue:
    severity: str  # error | warning
    code: str
    target_id: str
    message: str


def _has_balanced_braces(text: str) -> bool:
    depth = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
        i += 1
    return depth == 0


def _has_balanced_inline_dollars(text: str) -> bool:
    count = 0
    i = 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            i += 2
            continue
        if text[i] == "$":
            count += 1
        i += 1
    return (count % 2) == 0


def validate_annotations(
    catalog: DocumentCatalog,
    annotations: list[dict[str, Any]],
    *,
    max_short_gloss_chars: int = 260,
    min_short_gloss_chars: int = 8,
    max_asides: int | None = None,
    min_aside_para_spacing: int = 2,
    require_full_symbol_coverage: bool = True,
) -> dict[str, Any]:
    """Validate symbol, expression, and marginalia annotations against the deterministic catalog."""
    issues: list[ValidationIssue] = []

    sym_by_id = {s.symbol_id: s for s in catalog.symbols}
    expr_by_id = {e.expr_id: e for e in catalog.expressions}
    para_by_id = {p.para_id: p for p in catalog.paragraphs}

    seen_syms: set[str] = set()
    seen_exprs: set[str] = set()
    asides: list[dict[str, Any]] = []

    for idx, rec in enumerate(annotations):
        kind = rec.get("kind")
        if kind == "symbol":
            sid = str(rec.get("symbol_id", ""))
            if not sid or sid not in sym_by_id:
                issues.append(
                    ValidationIssue("error", "unknown_symbol_id", sid or f"record_{idx}", f"Symbol ID '{sid}' not in catalog.")
                )
                continue
            if sid in seen_syms:
                issues.append(ValidationIssue("warning", "duplicate_symbol", sid, f"Duplicate annotation for symbol '{sid}'."))
            seen_syms.add(sid)

            short = str(rec.get("short_gloss", "")).strip()
            global_role = str(rec.get("global_role", "")).strip()
            if len(short) < min_short_gloss_chars:
                issues.append(
                    ValidationIssue("error", "short_gloss_too_short", sid, f"short_gloss too short ({len(short)} chars): {short!r}")
                )
            elif len(short) > max_short_gloss_chars:
                issues.append(
                    ValidationIssue("warning", "short_gloss_too_long", sid, f"short_gloss exceeds tooltip budget ({len(short)} > {max_short_gloss_chars} chars).")
                )
            if _TAUTOLOGY_RE.match(short):
                issues.append(
                    ValidationIssue("warning", "tautological_gloss", sid, f"short_gloss looks circular/tautological: {short!r}")
                )
            if not global_role:
                issues.append(ValidationIssue("warning", "missing_global_role", sid, "Missing global_role explanation."))
            for field_name, val in (("short_gloss", short), ("global_role", global_role)):
                if not _has_balanced_braces(val):
                    issues.append(ValidationIssue("error", "unbalanced_braces", sid, f"Unbalanced braces in {field_name}."))
                if not _has_balanced_inline_dollars(val):
                    issues.append(ValidationIssue("error", "unbalanced_dollars", sid, f"Unbalanced '$' delimiters in {field_name}."))

            # Overloading check
            srec = sym_by_id[sid]
            if srec.overloading_suspect:
                confirmed = rec.get("single_meaning_confirmed")
                overrides = rec.get("scope_overrides") or []
                if not overrides and confirmed is not True:
                    issues.append(
                        ValidationIssue(
                            "warning",
                            "unresolved_overloading_suspect",
                            sid,
                            "Symbol was flagged as overloading_suspect; confirm single_meaning_confirmed=true or add scope_overrides.",
                        )
                    )

        elif kind == "expression":
            eid = str(rec.get("expr_id", ""))
            if not eid or eid not in expr_by_id:
                issues.append(
                    ValidationIssue("error", "unknown_expr_id", eid or f"record_{idx}", f"Expression ID '{eid}' not in catalog.")
                )
                continue
            if eid in seen_exprs:
                issues.append(ValidationIssue("warning", "duplicate_expression", eid, f"Duplicate annotation for expression '{eid}'."))
            seen_exprs.add(eid)

            expr = expr_by_id[eid]
            short = str(rec.get("short_gloss", "")).strip()
            if len(short) < min_short_gloss_chars:
                issues.append(ValidationIssue("error", "short_gloss_too_short", eid, f"Expression short_gloss too short: {short!r}"))
            if not _has_balanced_braces(short) or not _has_balanced_inline_dollars(short):
                issues.append(ValidationIssue("error", "broken_tex_in_gloss", eid, "Unbalanced braces or '$' in expression short_gloss."))

            valid_span_ids = {sp.span_id for sp in expr.sub_spans}
            for sp_id in (rec.get("sub_span_glosses") or {}).keys():
                if sp_id not in valid_span_ids:
                    issues.append(
                        ValidationIssue("error", "hallucinated_span_id", eid, f"sub_span_glosses references unknown span_id '{sp_id}'.")
                    )

            valid_sym_ids = set(expr.symbol_ids)
            for sym_id in (rec.get("local_symbol_notes") or {}).keys():
                if sym_id not in valid_sym_ids:
                    issues.append(
                        ValidationIssue("error", "ungrounded_symbol_ref", eid, f"local_symbol_notes references symbol '{sym_id}' not present in {eid}.")
                    )

        elif kind == "aside":
            aid = str(rec.get("aside_id", f"aside_{idx}"))
            pid = str(rec.get("para_id", ""))
            atype = str(rec.get("aside_type", ""))
            body = str(rec.get("body", "")).strip()
            if pid not in para_by_id:
                issues.append(ValidationIssue("error", "unknown_para_id", aid, f"Aside references unknown para_id '{pid}'."))
            if atype not in _VALID_ASIDE_TYPES:
                issues.append(
                    ValidationIssue("warning", "unknown_aside_type", aid, f"Aside type '{atype}' not in {sorted(_VALID_ASIDE_TYPES)}.")
                )
            if len(body) < 20:
                issues.append(ValidationIssue("warning", "aside_body_too_short", aid, "Aside body is very short (<20 chars)."))
            if not _has_balanced_braces(body) or not _has_balanced_inline_dollars(body):
                issues.append(ValidationIssue("error", "broken_tex_in_aside", aid, "Unbalanced braces or '$' in aside body."))
            for ref_sid in rec.get("referenced_symbols") or []:
                if ref_sid not in sym_by_id:
                    issues.append(
                        ValidationIssue("error", "unknown_symbol_ref_in_aside", aid, f"Aside references unknown symbol_id '{ref_sid}'.")
                    )
            asides.append(rec)

        else:
            issues.append(ValidationIssue("error", "unknown_record_kind", f"record_{idx}", f"Unknown annotation kind: {kind!r}"))

    # Coverage check for non-bound symbols
    expected_syms = [s.symbol_id for s in catalog.symbols if not s.only_bound]
    missing_syms = [sid for sid in expected_syms if sid not in seen_syms]
    if require_full_symbol_coverage and missing_syms:
        for sid in missing_syms:
            issues.append(
                ValidationIssue("warning", "missing_symbol_annotation", sid, f"Free symbol '{sym_by_id[sid].canonical_tex}' ({sid}) has no annotation.")
            )

    # Marginalia density & spacing check
    if asides:
        if max_asides is not None and len(asides) > max_asides:
            issues.append(
                ValidationIssue("warning", "aside_budget_exceeded", "document", f"Generated {len(asides)} asides, exceeding budget {max_asides}.")
            )
        aside_paras = sorted(
            (para_by_id[a["para_id"]].para_index, a.get("aside_id", ""))
            for a in asides
            if a.get("para_id") in para_by_id
        )
        for (p1, id1), (p2, id2) in zip(aside_paras, aside_paras[1:], strict=False):
            if (p2 - p1) < min_aside_para_spacing:
                issues.append(
                    ValidationIssue(
                        "warning",
                        "cramped_marginalia",
                        id2,
                        f"Asides '{id1}' (p_{p1:04d}) and '{id2}' (p_{p2:04d}) are closer than min spacing {min_aside_para_spacing}.",
                    )
                )

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    return {
        "ok": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "coverage": {
            "annotated_free_symbols": len(seen_syms & set(expected_syms)),
            "total_free_symbols": len(expected_syms),
            "annotated_expressions": len(seen_exprs),
            "total_display_expressions": sum(1 for e in catalog.expressions if e.display),
            "asides": len(asides),
        },
        "issues": [asdict(i) for i in issues],
    }
