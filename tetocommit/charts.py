"""Plotly figure builders with colorblind-safe palettes (Owner: Jessica)."""

from __future__ import annotations

from typing import Any

from tetocommit.models import AnalysisSummary, BenchmarkResult


def build_author_chart(summary: AnalysisSummary) -> Any:
    """Return Plotly figure showing commits per author."""
    raise NotImplementedError("Owned by Jessica (FR-08, NFR-05).")


def build_timeline_chart(summary: AnalysisSummary) -> Any:
    """Return Plotly figure showing daily commit activity (UTC)."""
    raise NotImplementedError("Owned by Jessica (FR-08, NFR-05).")


def build_category_chart(summary: AnalysisSummary) -> Any:
    """Return Plotly figure showing commit message prefix distribution."""
    raise NotImplementedError("Owned by Jessica (FR-08, NFR-05).")


def build_benchmark_comparison_charts(results: list[BenchmarkResult]) -> dict[str, Any]:
    """Return Plotly figures comparing time, throughput, speedup vs ideal, and CPU/RAM."""
    raise NotImplementedError("Owned by Jessica (FR-08, NFR-05).")
