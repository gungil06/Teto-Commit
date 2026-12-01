"""Batch partitioning and sequential/parallel worker coordination (Owner: Edbert)."""

from __future__ import annotations

from tetocommit.models import AnalysisSummary, CommitRecord, Task, WorkerResult


def create_batches(
    records: list[CommitRecord],
    batch_size: int,
    job_id: str,
) -> list[Task]:
    """Split records into disjoint Task batches of size batch_size (1..10000)."""
    raise NotImplementedError("Owned by Edbert (FR-04).")


def run_sequential(
    records: list[CommitRecord],
    batch_size: int,
) -> tuple[AnalysisSummary, list[WorkerResult]]:
    """Process batches sequentially and return merged summary plus per-batch results."""
    raise NotImplementedError("Owned by Edbert (FR-04, FR-05).")


def run_parallel(
    records: list[CommitRecord],
    workers: int,
    batch_size: int,
) -> tuple[AnalysisSummary, list[WorkerResult]]:
    """Process batches via per-run ProcessPoolExecutor (Windows spawn safe).

    workers must be in 1..8 (standard presets: 1, 2, 4). Pool is created and
    closed within each run.
    """
    raise NotImplementedError("Owned by Edbert (FR-04, FR-05, NFR-03).")
