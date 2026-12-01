"""CLI wrapper for Grandpa's production readiness audit."""

from __future__ import annotations

from grandpa.platform.production_audit import main

if __name__ == "__main__":
    raise SystemExit(main())
