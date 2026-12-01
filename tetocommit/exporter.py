"""Formula-injection-safe CSV export for analysis and benchmarks (Owner: Jhonson)."""

from __future__ import annotations

from pathlib import Path

from tetocommit.models import AnalysisSummary, BenchmarkResult


def sanitize_csv_cell(value: object) -> str:
    """Prefix string values starting with =, +, -, @, \\t, or \\r (after leading spaces) with '."""
    raise NotImplementedError("Owned by Jhonson (FR-09, NFR-04.3).")


def export_summary_csv(
    summary: AnalysisSummary,
    output_path: str | Path | None = None,
) -> str:
    """Serialize AnalysisSummary to CSV text and optionally write to output_path."""
    raise NotImplementedError("Owned by Jhonson (FR-09, NFR-04.3).")


def export_benchmarks_csv(
    results: list[BenchmarkResult],
    output_path: str | Path | None = None,
) -> str:
    """Serialize BenchmarkResult rows to CSV text and optionally write to output_path."""
    raise NotImplementedError("Owned by Jhonson (FR-09, NFR-04.3).")
