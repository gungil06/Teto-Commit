"""Unit tests for tetocommit.analyzer (FR-03, FR-05, NFR-01)."""

from __future__ import annotations

import json
import pickle
import random
from pathlib import Path

import pytest

from tetocommit.analyzer import (
    analyze_records,
    classify_message,
    merge_partial_summaries,
    tokenize_message,
)
from tetocommit.models import CommitRecord, PartialSummary, WorkerResult


def _rec(sha: str, author: str, date: str, msg: str) -> CommitRecord:
    return CommitRecord(sha, author, f"{date}T10:00:00+00:00", date, msg)


RECORDS = [
    _rec("1", "Ana", "2026-01-01", "feat: add login page"),
    _rec("2", "Budi", "2026-01-01", "FIX(auth): token expired\n\nDetail the fix"),
    _rec("3", "Ana", "2026-01-02", "docs: update README"),
    _rec("4", "Cici", "2026-01-02", "refactor code 🚀"),
    _rec("5", "Ana", "2026-01-03", ""),
    _rec("6", "Budi", "2026-01-03", "Feat(ui)!: new theme"),
    _rec("7", "Cici", "2026-01-03", "The fix for the bug"),
]


def _results(batch_size: int) -> list[WorkerResult]:
    chunks = [RECORDS[i : i + batch_size] for i in range(0, len(RECORDS), batch_size)]
    return [
        WorkerResult(batch_id=i, worker_pid=1000 + i % 4, summary=analyze_records(c), elapsed_seconds=0.0)
        for i, c in enumerate(chunks)
    ]


def _sequential_baseline():
    return merge_partial_summaries(
        [WorkerResult(batch_id=0, worker_pid=1, summary=analyze_records(RECORDS), elapsed_seconds=0.0)]
    )


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("feat: x", "feat"),
        ("feat(ui): x", "feat"),
        ("FIX: x", "fix"),
        ("  Docs(readme): x", "docs"),
        ("feature: x", "other"),
        ("the fix: x", "other"),
        ("", "other"),
    ],
)
def test_classify_message(message: str, expected: str) -> None:
    assert classify_message(message) == expected


def test_tokenize_message_is_deterministic_and_filters_stopwords() -> None:
    text = "The Fix, for the BUG! 🚀 bug-fix"
    assert tokenize_message(text) == ["fix", "bug", "bug", "fix"]
    assert tokenize_message(text) == tokenize_message(text)


def test_analyze_records_counts_and_invariants() -> None:
    s = analyze_records(RECORDS)
    assert s.total_commits == len(RECORDS)
    assert sum(s.by_author.values()) == s.total_commits
    assert sum(s.by_date.values()) == s.total_commits
    assert sum(s.by_category.values()) == s.total_commits
    assert s.by_category == {"feat": 2, "fix": 1, "docs": 1, "other": 3}
    assert s.by_author == {"Ana": 3, "Budi": 2, "Cici": 2}
    assert s.word_counts["fix"] == 3
    assert sum(s.word_counts.values()) == 21


def test_analyze_records_empty() -> None:
    s = analyze_records([])
    assert s.total_commits == 0
    assert s.by_category == {"feat": 0, "fix": 0, "docs": 0, "other": 0}


@pytest.mark.parametrize("batch_size", [1, 2, 3, 7, 100])
def test_parallel_equals_sequential_for_any_batch_size_and_order(batch_size: int) -> None:
    baseline = _sequential_baseline()
    results = _results(batch_size)
    assert merge_partial_summaries(results) == baseline
    shuffled = results[:]
    random.Random(42).shuffle(shuffled)
    assert merge_partial_summaries(shuffled) == baseline


def test_merge_is_idempotent_for_duplicate_batch_ids() -> None:
    results = _results(2)
    once = merge_partial_summaries(results)
    assert merge_partial_summaries(results + results) == once
    assert once.total_commits == len(RECORDS)


def test_merge_uses_first_result_for_duplicate_batch_ids() -> None:
    successful = _results(2)
    duplicate_failure = WorkerResult(
        batch_id=successful[0].batch_id,
        worker_pid=1,
        summary=None,
        elapsed_seconds=0.0,
        error="late duplicate failure",
    )
    expected = merge_partial_summaries(successful)
    assert (
        merge_partial_summaries([successful[0], duplicate_failure, *successful[1:]])
        == expected
    )

    failed_first = WorkerResult(
        batch_id=successful[0].batch_id,
        worker_pid=1,
        summary=None,
        elapsed_seconds=0.0,
        error="first result failed",
    )
    with pytest.raises(ValueError, match=str(failed_first.batch_id)):
        merge_partial_summaries([failed_first, *successful])


def test_merge_rejects_failed_batch() -> None:
    results = _results(3)
    results.append(WorkerResult(batch_id=99, worker_pid=1, summary=None, elapsed_seconds=0.0, error="boom"))
    with pytest.raises(ValueError, match="99"):
        merge_partial_summaries(results)


def test_merge_rejects_missing_summary_without_error() -> None:
    result = WorkerResult(batch_id=7, worker_pid=1, summary=None, elapsed_seconds=0.0)
    with pytest.raises(ValueError, match="7"):
        merge_partial_summaries([result])


def test_summaries_are_picklable_for_spawn() -> None:
    s = analyze_records(RECORDS)
    assert pickle.loads(pickle.dumps(s)) == s
    assert isinstance(s, PartialSummary)


def test_sample_commits_json_is_analyzable() -> None:
    path = Path(__file__).resolve().parent.parent / "data" / "sample_commits.json"
    records = [CommitRecord(**row) for row in json.loads(path.read_text(encoding="utf-8"))]
    s = analyze_records(records)
    assert s.total_commits == len(records) > 0
    assert sum(s.by_author.values()) == sum(s.by_date.values()) == len(records)