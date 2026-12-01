"""Git repository validation and commit extraction (Owner: Louis)."""

from __future__ import annotations

from pathlib import Path

from tetocommit.models import CommitRecord, DEFAULT_MAX_COMMITS


def validate_repo_path(raw_path: str) -> Path:
    """Validate that raw_path points to an existing local Git repository.

    Must normalize with Path(raw_path).resolve(strict=True), reject non-dirs,
    run ``git rev-parse --git-dir`` without shell=True, and raise ValueError
    with a friendly message (including safe.directory guidance on dubious
    ownership).
    """
    raise NotImplementedError("Owned by Louis (FR-01, NFR-04.1, NFR-04.2).")


def extract_commits(
    repo_path: str | Path,
    max_commits: int = DEFAULT_MAX_COMMITS,
) -> list[CommitRecord]:
    """Extract HEAD commit history (including merges) via ``git log``.

    Must use list-form subprocess args (no shell=True), GIT_TERMINAL_PROMPT=0,
    timeout=60, author display name (%aN, no email), UTC author date (%aI),
    and full commit message (%B).
    """
    raise NotImplementedError("Owned by Louis (FR-02, NFR-04.2, NFR-04.6).")
