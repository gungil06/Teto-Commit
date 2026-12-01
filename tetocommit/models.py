"""Shared picklable data models and validation bounds for TetoCommit.

All structures use plain Python primitives and standard collections so they
serialize safely across Windows ``multiprocessing`` (``spawn``) workers.
"""

from __future__ import annotations

from dataclasses import dataclass

# Shared validation bounds (FR-01, NFR-03, NFR-04.1)
VALID_WORKER_COUNTS: tuple[int, ...] = (1, 2, 4)
MIN_WORKERS: int = 1
MAX_WORKERS: int = 8
MIN_BATCH_SIZE: int = 1
MAX_BATCH_SIZE: int = 10_000
DEFAULT_MAX_COMMITS: int = 50_000
MIN_MAX_COMMITS: int = 1
MAX_MAX_COMMITS: int = 100_000
GIT_TIMEOUT_SECONDS: int = 60


@dataclass
class CommitRecord:
    """Normalized commit metadata extracted from Git (author email omitted)."""

    sha: str
    author: str
    timestamp: str  # ISO-8601 UTC
    date_utc: str  # YYYY-MM-DD derived from author date (%aI) in UTC
    message: str  # Full commit message (%B)


@dataclass
class Task:
    """Disjoint batch of commits dispatched to a worker."""

    job_id: str
    batch_id: int
    records: list[CommitRecord]


@dataclass
class PartialSummary:
    """Aggregated counts produced by processing a single Task."""

    total_commits: int
    by_author: dict[str, int]
    by_date: dict[str, int]
    by_category: dict[str, int]
    word_counts: dict[str, int]


@dataclass
class WorkerResult:
    """Execution result for one batch, including worker PID and timing."""

    batch_id: int
    worker_pid: int
    summary: PartialSummary | None
    elapsed_seconds: float
    error: str | None = None

    def __post_init__(self) -> None:
        if self.error is not None and self.summary is not None:
            raise ValueError("WorkerResult.summary must be None when error is set.")


@dataclass
class AnalysisSummary:
    """Final merged repository activity summary across all unique batch IDs."""

    total_commits: int
    by_author: dict[str, int]
    by_date: dict[str, int]
    by_category: dict[str, int]
    word_counts: dict[str, int]


@dataclass
class BenchmarkResult:
    """Performance and correctness measurements for one benchmark run."""

    mode: str
    workers: int
    batch_size: int
    repetition: int
    total_commits: int
    elapsed_seconds: float
    throughput: float
    speedup: float
    efficiency: float
    cpu_percent_avg: float
    cpu_percent_peak: float
    memory_mb_peak: float
    matches_sequential: bool
