"""Unit tests for shared picklable data models in tetocommit.models."""

from __future__ import annotations

import dataclasses
import pickle

from tetocommit.models import (
    AnalysisSummary,
    BenchmarkResult,
    CommitRecord,
    PartialSummary,
    Task,
    WorkerResult,
)


def test_commit_record_has_no_email_field() -> None:
    field_names = {f.name for f in dataclasses.fields(CommitRecord)}
    assert "email" not in field_names
    assert field_names == {"sha", "author", "timestamp", "date_utc", "message"}


def test_worker_result_rejects_summary_with_error() -> None:
    partial = PartialSummary(1, {"Ada": 1}, {"2026-01-01": 1}, {"feat": 1}, {"init": 1})
    try:
        WorkerResult(batch_id=0, worker_pid=1234, summary=partial, elapsed_seconds=0.1, error="boom")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError when both error and summary are set")

    ok = WorkerResult(batch_id=0, worker_pid=1234, summary=None, elapsed_seconds=0.1, error="boom")
    assert ok.summary is None and ok.error == "boom"


def test_all_models_pickle_roundtrip() -> None:
    rec = CommitRecord(
        sha="abc123",
        author="Ada Lovelace",
        timestamp="2026-02-06T10:00:00+00:00",
        date_utc="2026-02-06",
        message="feat: initial commit\n\nwith body",
    )
    task = Task(job_id="job-1", batch_id=0, records=[rec])
    partial = PartialSummary(1, {"Ada Lovelace": 1}, {"2026-02-06": 1}, {"feat": 1}, {"initial": 1})
    worker_res = WorkerResult(batch_id=0, worker_pid=42, summary=partial, elapsed_seconds=0.05)
    summary = AnalysisSummary(1, {"Ada Lovelace": 1}, {"2026-02-06": 1}, {"feat": 1}, {"initial": 1})
    bench = BenchmarkResult(
        mode="parallel",
        workers=2,
        batch_size=100,
        repetition=1,
        total_commits=1,
        elapsed_seconds=0.05,
        throughput=20.0,
        speedup=1.0,
        efficiency=0.5,
        cpu_percent_avg=12.5,
        cpu_percent_peak=25.0,
        memory_mb_peak=48.0,
        matches_sequential=True,
    )

    for obj in (rec, task, partial, worker_res, summary, bench):
        assert pickle.loads(pickle.dumps(obj)) == obj


def test_analysis_summary_equality() -> None:
    a = AnalysisSummary(2, {"A": 1, "B": 1}, {"2026-02-06": 2}, {"feat": 2}, {"hi": 2})
    b = AnalysisSummary(2, {"B": 1, "A": 1}, {"2026-02-06": 2}, {"feat": 2}, {"hi": 2})
    c = AnalysisSummary(2, {"A": 2}, {"2026-02-06": 2}, {"feat": 2}, {"hi": 2})
    assert a == b
    assert a != c


if __name__ == "__main__":
    test_commit_record_has_no_email_field()
    test_worker_result_rejects_summary_with_error()
    test_all_models_pickle_roundtrip()
    test_analysis_summary_equality()
    print("All model tests passed.")
