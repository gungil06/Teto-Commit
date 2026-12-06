"""Unit and integration tests for tetocommit.collector (Owner: Louis)."""

from __future__ import annotations

import dataclasses
import json
import os
from pathlib import Path
import pickle
import shutil
import subprocess

import pytest

from tetocommit.collector import (
    ALLOWED_WORKER_COUNTS,
    CollectorError,
    collect_commits,
    load_sample_commits,
    validate_parameters,
    validate_repo_path,
)
from tetocommit.models import CommitRecord

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="Git CLI executable is required on PATH for collector tests.",
)


def _git_env(
    author_name: str = "Test Author",
    author_email: str = "author@synthetic.invalid",
    author_date: str = "2025-03-01T12:00:00+00:00",
    committer_name: str | None = None,
    committer_email: str | None = None,
    committer_date: str | None = None,
) -> dict[str, str]:
    """Build an isolated Git environment without mutating os.environ."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_AUTHOR_NAME"] = author_name
    env["GIT_AUTHOR_EMAIL"] = author_email
    env["GIT_AUTHOR_DATE"] = author_date
    env["GIT_COMMITTER_NAME"] = committer_name or author_name
    env["GIT_COMMITTER_EMAIL"] = committer_email or author_email
    env["GIT_COMMITTER_DATE"] = committer_date or author_date
    return env


def _run_git_cmd(
    repo: Path,
    args: list[str],
    *,
    env: dict[str, str] | None = None,
    stdin_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run a Git command for test repo setup using safe list-form args."""
    cmd = ["git", "-C", str(repo), "-c", "commit.gpgsign=false", *args]
    result = subprocess.run(
        cmd,
        input=stdin_bytes,
        capture_output=True,
        text=False,
        shell=False,
        timeout=30,
        env=env or _git_env(),
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace")
        raise AssertionError(f"Git setup command failed ({cmd}): {stderr}")
    return result


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    """Create a throwaway local Git repository with GPG signing disabled."""
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", str(repo)],
        capture_output=True,
        text=False,
        shell=False,
        timeout=30,
        check=True,
    )
    _run_git_cmd(repo, ["config", "commit.gpgsign", "false"])
    _run_git_cmd(repo, ["config", "user.name", "Repo Setup"])
    _run_git_cmd(repo, ["config", "user.email", "setup@synthetic.invalid"])
    return repo


def _commit_message(
    repo: Path,
    message: str,
    *,
    author_name: str = "Test Author",
    author_email: str = "author@synthetic.invalid",
    author_date: str = "2025-03-01T12:00:00+00:00",
    verbatim: bool = False,
) -> None:
    """Create a commit from UTF-8 bytes via stdin to avoid platform encoding issues."""
    args = ["commit", "--allow-empty", "--allow-empty-message", "-F", "-"]
    if verbatim:
        args.append("--cleanup=verbatim")
    _run_git_cmd(
        repo,
        args,
        env=_git_env(
            author_name=author_name,
            author_email=author_email,
            author_date=author_date,
        ),
        stdin_bytes=message.encode("utf-8"),
    )


def _rev_list_count(repo: Path) -> int:
    """Return exact commit count reachable from HEAD via git rev-list."""
    proc = _run_git_cmd(repo, ["rev-list", "--count", "HEAD"])
    return int(proc.stdout.decode("utf-8").strip())


# ---------------------------------------------------------------------------
# FR-02: Extraction, Parsing, Merge Commits, UTC Rollover, No Email
# ---------------------------------------------------------------------------


def test_collect_commits_count_matches_rev_list_and_includes_merge(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _commit_message(repo, "init: base commit", author_date="2025-03-01T10:00:00+00:00")
    base_branch = (
        _run_git_cmd(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
        .stdout.decode("utf-8")
        .strip()
    )

    _run_git_cmd(repo, ["checkout", "-b", "feature/branch"])
    _commit_message(repo, "feat: branch work", author_date="2025-03-01T11:00:00+00:00")

    _run_git_cmd(repo, ["checkout", base_branch])
    _commit_message(repo, "docs: main work", author_date="2025-03-01T12:00:00+00:00")

    _run_git_cmd(
        repo,
        ["merge", "--no-ff", "feature/branch", "-m", "Merge feature/branch"],
        env=_git_env(author_date="2025-03-01T13:00:00+00:00"),
    )

    records = collect_commits(repo, max_commits=None)
    assert len(records) == _rev_list_count(repo) == 4
    assert any(rec.message.startswith("Merge feature/branch") for rec in records)


def test_collect_commits_parses_multiline_quotes_emoji_empty_and_preserves_content(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)

    _commit_message(repo, "", author_name="Empty Msg Author")
    multiline_msg = "feat(ui): support \"double\" & 'single' quotes 🚀\n\n- Café naïve\n- line 2"
    _commit_message(repo, multiline_msg, author_name="Unicode Author 📝")
    _commit_message(repo, "preserve extra newline\n\n", verbatim=True)

    records = collect_commits(repo, max_commits=None)
    assert len(records) == 3

    # git log returns newest first
    assert records[0].message == "preserve extra newline\n"
    assert records[1].author == "Unicode Author 📝"
    assert records[1].message == multiline_msg
    assert records[2].author == "Empty Msg Author"
    assert records[2].message == ""


def test_collect_commits_converts_plus_0700_to_utc_and_rolls_date_back(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _commit_message(
        repo,
        "fix: timezone boundary rollover",
        author_date="2025-03-02T01:30:00+07:00",
    )

    records = collect_commits(repo)
    assert len(records) == 1
    assert records[0].timestamp == "2025-03-01T18:30:00+00:00"
    assert records[0].date_utc == "2025-03-01"


def test_collect_commits_respects_max_commits_and_bounds(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    for idx in range(5):
        _commit_message(
            repo,
            f"feat: commit {idx}",
            author_date=f"2025-03-0{idx + 1}T10:00:00+00:00",
        )

    limited = collect_commits(repo, max_commits=2)
    assert len(limited) == 2
    assert limited[0].message == "feat: commit 4"
    assert limited[1].message == "feat: commit 3"

    for invalid_limit in (0, -1, 100_001, True, 2.5):
        with pytest.raises(CollectorError):
            collect_commits(repo, max_commits=invalid_limit)  # type: ignore[arg-type]


def test_collect_commits_never_leaks_author_or_committer_email(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    secret_author_email = "private.author.secret@hidden.example"
    secret_committer_email = "private.committer.secret@hidden.example"
    _run_git_cmd(
        repo,
        ["commit", "--allow-empty", "-m", "feat: privacy check"],
        env=_git_env(
            author_name="Public Display Name",
            author_email=secret_author_email,
            committer_name="Public Committer",
            committer_email=secret_committer_email,
        ),
    )

    records = collect_commits(repo)
    assert len(records) == 1
    rec = records[0]
    assert not hasattr(rec, "email")
    field_names = {f.name for f in dataclasses.fields(rec)}
    assert "email" not in field_names
    assert secret_author_email not in repr(rec)
    assert secret_committer_email not in repr(rec)
    assert "@" not in rec.author


def test_collect_commits_empty_repo_raises_friendly_error(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    resolved = validate_repo_path(repo)
    assert resolved == repo.resolve()

    with pytest.raises(CollectorError) as exc_info:
        collect_commits(repo)
    assert "no commits" in str(exc_info.value).lower()


def test_collect_commits_are_picklable_for_windows_spawn(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _commit_message(repo, "feat: pickle check 🚀")
    records = collect_commits(repo)

    roundtripped = pickle.loads(pickle.dumps(records))
    assert roundtripped == records


# ---------------------------------------------------------------------------
# FR-01: Path Validation & Parameter Validation
# ---------------------------------------------------------------------------


def test_validate_repo_path_rejects_invalid_inputs_without_leaking_paths(
    tmp_path: Path,
) -> None:
    regular_file = tmp_path / "notes.txt"
    regular_file.write_text("not a repo", encoding="utf-8")

    plain_dir = tmp_path / "plain_dir"
    plain_dir.mkdir()

    missing_dir = tmp_path / "does_not_exist"
    traversal_missing = str(plain_dir / ".." / "does_not_exist")
    traversal_non_repo = str(plain_dir / ".." / "plain_dir")

    invalid_inputs: list[object] = [
        "",
        "   \t\n  ",
        missing_dir,
        regular_file,
        plain_dir,
        f"{plain_dir}\x00evil",
        traversal_missing,
        traversal_non_repo,
        None,
        123,
    ]

    for bad in invalid_inputs:
        with pytest.raises(CollectorError) as exc_info:
            validate_repo_path(bad)  # type: ignore[arg-type]
        msg = str(exc_info.value)
        assert msg
        assert str(tmp_path) not in msg
        assert "Traceback" not in msg


def test_validate_parameters_accepts_allowed_and_rejects_invalid() -> None:
    assert ALLOWED_WORKER_COUNTS == frozenset({1, 2, 4})

    validate_parameters(1, 1, 1)
    validate_parameters(2, 500, None)
    validate_parameters(4, 10_000, 100_000)

    invalid_cases: list[tuple[object, object, object]] = [
        (0, 100, None),
        (-1, 100, None),
        (True, 100, None),
        (False, 100, None),
        (2.0, 100, None),
        (3, 100, None),
        (5, 100, None),
        (9, 100, None),
        (2, 0, None),
        (2, -10, None),
        (2, True, None),
        (2, 10.5, None),
        (2, 10_001, None),
        (2, 100, 0),
        (2, 100, -5),
        (2, 100, True),
        (2, 100, 1.5),
        (2, 100, 100_001),
    ]

    for workers, batch_size, max_commits in invalid_cases:
        with pytest.raises(CollectorError):
            validate_parameters(
                workers,  # type: ignore[arg-type]
                batch_size,  # type: ignore[arg-type]
                max_commits,  # type: ignore[arg-type]
            )


# ---------------------------------------------------------------------------
# NFR-04.2 & RISK-06: Mocked Subprocess Safety, Dubious Ownership, Timeouts
# ---------------------------------------------------------------------------


def test_subprocess_run_uses_safe_list_args_timeout_and_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "mocked_repo"
    repo.mkdir()
    monkeypatch.delenv("GIT_TERMINAL_PROMPT", raising=False)

    calls: list[tuple[list[str], dict[str, object]]] = []
    fake_log = (
        b"1111111111111111111111111111111111111111\x1f"
        b"Mock Author\x1f"
        b"2025-03-02T01:30:00+07:00\x1f"
        b"feat: mocked\n\x00"
    )

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append((cmd, dict(kwargs)))
        if "rev-parse" in cmd:
            return subprocess.CompletedProcess(cmd, 0, b".git\n", b"")
        return subprocess.CompletedProcess(cmd, 0, fake_log, b"")

    monkeypatch.setattr(subprocess, "run", fake_run)

    records = collect_commits(repo, max_commits=10)
    assert len(records) == 1
    assert records[0].date_utc == "2025-03-01"
    assert "GIT_TERMINAL_PROMPT" not in os.environ
    assert len(calls) == 2

    for cmd, kwargs in calls:
        assert isinstance(cmd, list)
        assert cmd[0] == "git"
        assert "--no-pager" in cmd
        assert "log.showSignature=false" in cmd
        assert "i18n.logOutputEncoding=UTF-8" in cmd
        assert kwargs.get("shell") is False
        assert kwargs.get("timeout") == 60
        assert kwargs.get("text") is False
        env = kwargs.get("env")
        assert isinstance(env, dict)
        assert env.get("GIT_TERMINAL_PROMPT") == "0"

    assert "rev-parse" in calls[0][0]
    assert "log" in calls[1][0]


def test_dubious_ownership_stderr_reports_safe_directory_guidance(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "untrusted_repo"
    repo.mkdir()

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        stderr = (
            b"fatal: detected dubious ownership in repository at 'C:/secret/path'\n"
            b"To add an exception for this directory, call:\n"
            b"\tgit config --global --add safe.directory C:/secret/path\n"
        )
        return subprocess.CompletedProcess(cmd, 128, b"", stderr)

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(CollectorError) as exc_info:
        validate_repo_path(repo)

    msg = str(exc_info.value)
    assert "dubious ownership" in msg.lower()
    assert "git config --global --add safe.directory <path>" in msg
    assert "C:/secret/path" not in msg


def test_subprocess_timeout_and_missing_git_raise_friendly_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    def raise_timeout(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=60)

    monkeypatch.setattr(subprocess, "run", raise_timeout)
    with pytest.raises(CollectorError) as timeout_exc:
        validate_repo_path(repo)
    assert "timed out" in str(timeout_exc.value).lower()

    def raise_missing_git(
        cmd: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", raise_missing_git)
    with pytest.raises(CollectorError) as missing_exc:
        validate_repo_path(repo)
    assert "not found" in str(missing_exc.value).lower()


def test_collect_commits_field_delimiter_inside_message_does_not_shift_fields(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "sep_repo"
    repo.mkdir()
    fake_log = (
        b"2222222222222222222222222222222222222222\x1f"
        b"Author Name\x1f"
        b"2025-03-01T12:00:00Z\x1f"
        b"msg part 1\x1fmsg part 2\n\x00"
    )

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        if "rev-parse" in cmd:
            return subprocess.CompletedProcess(cmd, 0, b".git\n", b"")
        return subprocess.CompletedProcess(cmd, 0, fake_log, b"")

    monkeypatch.setattr(subprocess, "run", fake_run)

    records = collect_commits(repo)
    assert len(records) == 1
    assert records[0].sha == "2222222222222222222222222222222222222222"
    assert records[0].author == "Author Name"
    assert records[0].timestamp == "2025-03-01T12:00:00+00:00"
    assert records[0].date_utc == "2025-03-01"
    assert records[0].message == "msg part 1\x1fmsg part 2"


# ---------------------------------------------------------------------------
# Sample Dataset Loading & Schema Validation
# ---------------------------------------------------------------------------


def test_load_sample_commits_is_cwd_independent_and_valid(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    records = load_sample_commits()

    assert 40 <= len(records) <= 60
    assert all(isinstance(rec, CommitRecord) for rec in records)
    assert all(not hasattr(rec, "email") for rec in records)
    assert any(rec.message == "" for rec in records)
    assert any("\n" in rec.message for rec in records)
    assert any('"' in rec.message and "'" in rec.message for rec in records)
    assert any("🚀" in rec.message for rec in records)
    assert any("<script>alert(1)</script>" in rec.message for rec in records)
    assert any(
        rec.author.startswith(("=", "+", "-", "@"))
        or rec.message.startswith(("=", "+", "-", "@"))
        for rec in records
    )
    assert len({rec.author for rec in records}) >= 4
    assert len({rec.date_utc for rec in records}) >= 5

    roundtripped = pickle.loads(pickle.dumps(records))
    assert roundtripped == records


def test_load_sample_commits_rejects_malformed_json_and_bad_schemas(
    tmp_path: Path,
) -> None:
    valid_item = {
        "sha": "a" * 40,
        "author": "Alya Pratama",
        "timestamp": "2026-02-01T12:00:00+00:00",
        "date_utc": "2026-02-01",
        "message": "feat: valid",
    }

    bad_payloads: list[str] = [
        "{not valid json",
        json.dumps({"not": "a list"}),
        json.dumps([]),
        json.dumps(["not-a-dict"]),
        json.dumps([{k: v for k, v in valid_item.items() if k != "message"}]),
        json.dumps([{**valid_item, "email": "leak@example.com"}]),
        json.dumps([{**valid_item, "sha": "short"}]),
        json.dumps([{**valid_item, "timestamp": "not-a-timestamp"}]),
        json.dumps([{**valid_item, "timestamp": "2026-02-01T12:00:00+07:00"}]),
        json.dumps([{**valid_item, "date_utc": "2026-02-02"}]),
    ]

    for idx, content in enumerate(bad_payloads):
        bad_file = tmp_path / f"bad_{idx}.json"
        bad_file.write_text(content, encoding="utf-8")
        with pytest.raises(CollectorError):
            load_sample_commits(bad_file)

    with pytest.raises(CollectorError):
        load_sample_commits(tmp_path / "missing_sample.json")

    with pytest.raises(CollectorError):
        load_sample_commits(tmp_path)
