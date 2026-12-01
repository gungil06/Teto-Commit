"""Controlled benchmark runner and CLI entry point (Owner: Ethan)."""

from __future__ import annotations

from tetocommit.models import BenchmarkResult, CommitRecord, VALID_WORKER_COUNTS


def run_benchmarks(
    records: list[CommitRecord],
    batch_size: int,
    repetitions: int = 5,
    worker_counts: tuple[int, ...] = VALID_WORKER_COUNTS,
) -> list[BenchmarkResult]:
    """Run sequential + parallel worker_counts x repetitions on identical records.

    Must verify matches_sequential for every run and never inject artificial delays.
    """
    raise NotImplementedError("Owned by Ethan (FR-07, NFR-02).")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for ``python -m tetocommit.benchmark``."""
    raise NotImplementedError("Owned by Ethan (FR-07, RISK-03).")


if __name__ == "__main__":
    raise SystemExit(main())
