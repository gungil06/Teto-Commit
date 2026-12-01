"""Commit activity and message analysis + idempotent aggregation (Owner: Kindy)."""

from __future__ import annotations

from tetocommit.models import AnalysisSummary, CommitRecord, PartialSummary, WorkerResult


def classify_message(message: str) -> str:
    """Classify commit prefix as 'feat', 'fix', 'docs', or 'other' (case-insensitive)."""
    raise NotImplementedError("Owned by Kindy (FR-03).")


def tokenize_message(message: str) -> list[str]:
    """Deterministically tokenize full commit message (lowercase alphanumeric, fixed stopwords)."""
    raise NotImplementedError("Owned by Kindy (FR-03).")


def analyze_records(records: list[CommitRecord]) -> PartialSummary:
    """Compute author, UTC date, prefix category, and word counts for a batch."""
    raise NotImplementedError("Owned by Kindy (FR-03).")


def merge_partial_summaries(results: list[WorkerResult]) -> AnalysisSummary:
    """Idempotently merge successful WorkerResults using seen_batch_ids.

    Duplicate batch_id entries must be ignored; failed results (error is not None)
    must not fabricate counts.
    """
    raise NotImplementedError("Owned by Kindy (FR-05, NFR-01).")
