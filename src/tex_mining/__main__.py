"""Allow running `python -m tex_mining ...`."""

from __future__ import annotations

from tex_mining.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
