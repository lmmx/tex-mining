"""Pluggable, idempotent renderers for TeX/KaTeX symbol annotations and marginalia."""

from __future__ import annotations

from tex_mining.renderers.marginalia import render_marginalia
from tex_mining.renderers.sidecar import build_sidecar_bundle, export_runtime_assets
from tex_mining.renderers.tooltip import (
    instrument_tex_subspans,
    render_inline_keys,
    render_tooltips,
)

__all__ = [
    "build_sidecar_bundle",
    "export_runtime_assets",
    "instrument_tex_subspans",
    "render_inline_keys",
    "render_marginalia",
    "render_tooltips",
]
