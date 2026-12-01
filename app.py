"""Thin Dash web interface entry point (Owner: Jessica).

Must bind only to 127.0.0.1 with debug=False by default (NFR-04.5), avoid
dangerously_allow_html=True (NFR-04.4), and guard startup under __main__
for Windows multiprocessing spawn safety (RISK-02).
"""

from __future__ import annotations

from typing import Any


def create_app() -> Any:
    """Create and configure the 3-view Dash app (Analysis, Workers, Benchmarks)."""
    raise NotImplementedError("Owned by Jessica (FR-08, NFR-04.4, NFR-04.5).")


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=8050, debug=False)
