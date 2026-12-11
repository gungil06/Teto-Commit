"""Commit activity and message analysis + idempotent aggregation (Owner: Kindy).

Pure functions only: no I/O, no global mutable state, no top-level execution,
so every function is safe to call inside Windows ``spawn`` worker processes
(NFR-03, NFR-04.10).
"""

from __future__ import annotations

import re
from collections import Counter

from tetocommit.models import AnalysisSummary, CommitRecord, PartialSummary, WorkerResult

#: Fixed category order; every summary always contains all four keys.
CATEGORIES: tuple[str, ...] = ("feat", "fix", "docs", "other")

#: Fixed stopword list so tokenization is deterministic (FR-03).
STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
        "had", "has", "have", "in", "into", "is", "it", "its", "of", "on", "or",
        "so", "that", "the", "their", "then", "there", "these", "this", "to",
        "was", "were", "will", "with",
        # Indonesian
        "dan", "di", "dari", "dengan", "ini", "itu", "ke", "untuk", "yang",
    }
)

# feat: / feat(scope): / fix!: ... at the start of the message, case-insensitive.
_CATEGORY_RE = re.compile(r"^(feat|fix|docs)(\([^)\n]*\))?!?:", re.IGNORECASE)
# Unicode letters/digits; punctuation, underscores and emoji act as separators.
_WORD_RE = re.compile(r"[^\W_]+")


def classify_message(message: str) -> str:
    """Classify commit prefix as 'feat', 'fix', 'docs', or 'other' (case-insensitive)."""
    match = _CATEGORY_RE.match(message.lstrip())
    return match.group(1).lower() if match else "other"


def tokenize_message(message: str) -> list[str]:
    """Deterministically tokenize full commit message (lowercase alphanumeric, fixed stopwords)."""
    return [w for w in _WORD_RE.findall(message.lower()) if w not in STOPWORDS]


def analyze_records(records: list[CommitRecord]) -> PartialSummary:
    """Compute author, UTC date, prefix category, and word counts for a batch."""
    by_author: Counter[str] = Counter()
    by_date: Counter[str] = Counter()
    by_category: Counter[str] = Counter({c: 0 for c in CATEGORIES})
    words: Counter[str] = Counter()

    for record in records:
        by_author[record.author] += 1
        by_date[record.date_utc] += 1
        by_category[classify_message(record.message)] += 1
        words.update(tokenize_message(record.message))

    return PartialSummary(
        total_commits=len(records),
        by_author=dict(by_author),
        by_date=dict(by_date),
        by_category=dict(by_category),
        word_counts=dict(words),
    )


def merge_partial_summaries(results: list[WorkerResult]) -> AnalysisSummary:
    """Idempotently merge successful WorkerResults using seen_batch_ids.

    Duplicate batch_id entries are ignored (first one wins); failed results
    (error is not None, or no summary) never contribute counts. Instead of
    returning a falsified summary, a ``ValueError`` naming the failed batch
    IDs is raised (NFR-01).
    """
    seen_batch_ids: set[int] = set()
    failed_batch_ids: set[int] = set()
    total = 0
    by_author: Counter[str] = Counter()
    by_date: Counter[str] = Counter()
    by_category: Counter[str] = Counter({c: 0 for c in CATEGORIES})
    words: Counter[str] = Counter()

    for result in results:
        if result.batch_id in seen_batch_ids:
            continue
        seen_batch_ids.add(result.batch_id)
        if result.error is not None or result.summary is None:
            failed_batch_ids.add(result.batch_id)
            continue
        part = result.summary
        total += part.total_commits
        by_author.update(part.by_author)
        by_date.update(part.by_date)
        by_category.update(part.by_category)
        words.update(part.word_counts)

    if failed_batch_ids:
        raise ValueError(f"Batch gagal atau kosong: {sorted(failed_batch_ids)}")

    return AnalysisSummary(
        total_commits=total,
        by_author=dict(by_author),
        by_date=dict(by_date),
        by_category=dict(by_category),
        word_counts=dict(words),
    )