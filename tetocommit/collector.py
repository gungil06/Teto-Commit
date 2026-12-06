"""Git repository validation and commit extraction (Owner: Louis)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import subprocess
from typing import NoReturn

from tetocommit.models import (
    CommitRecord,
    DEFAULT_MAX_COMMITS,
    GIT_TIMEOUT_SECONDS,
    MAX_BATCH_SIZE,
    MAX_MAX_COMMITS,
    MAX_WORKERS,
    MIN_BATCH_SIZE,
    MIN_MAX_COMMITS,
    MIN_WORKERS,
    VALID_WORKER_COUNTS,
)

logger = logging.getLogger(__name__)

# FR-01: UI/benchmark presets {1, 2, 4} within safe NFR-04.1 bounds 1..8.
ALLOWED_WORKER_COUNTS: frozenset[int] = frozenset(VALID_WORKER_COUNTS)

_FIELD_SEPARATOR = "\x1f"
_LOG_FORMAT = "%H%x1f%aN%x1f%aI%x1f%B"
_REQUIRED_SAMPLE_KEYS: frozenset[str] = frozenset(
    {"sha", "author", "timestamp", "date_utc", "message"}
)
_HEX_CHARS: frozenset[str] = frozenset("0123456789abcdefABCDEF")
_DEFAULT_SAMPLE_PATH: Path = (
    Path(__file__).resolve().parent.parent / "data" / "sample_commits.json"
)


class CollectorError(Exception):
    """User-safe exception raised when validation or Git extraction fails."""


def _require_int(value: object, name: str) -> int:
    """Ensure ``value`` is a strict ``int`` (rejecting ``bool`` and other types)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise CollectorError(f"{name} must be an integer.")
    return value


def _validate_max_commits(max_commits: int | None) -> int | None:
    """Validate optional ``max_commits`` bound against NFR-04.1 limits."""
    if max_commits is None:
        return None
    count = _require_int(max_commits, "max_commits")
    if count < MIN_MAX_COMMITS or count > MAX_MAX_COMMITS:
        raise CollectorError(
            f"max_commits must be between {MIN_MAX_COMMITS} and {MAX_MAX_COMMITS}."
        )
    return count


def _normalize_path_text(raw: str | os.PathLike[str], label: str) -> str:
    """Convert a path-like input to string and reject empty or NUL-containing values."""
    try:
        raw_str = os.fspath(raw)
    except TypeError as exc:
        logger.warning("Invalid %s type %s: %s", label, type(raw).__name__, exc)
        raise CollectorError(f"{label} must be a valid path.") from exc

    if not isinstance(raw_str, str):
        logger.warning("Non-string %s path value: %s", label, type(raw_str).__name__)
        raise CollectorError(f"{label} must be a text path.")

    if not raw_str or not raw_str.strip():
        raise CollectorError(f"{label} cannot be empty.")

    if "\x00" in raw_str:
        raise CollectorError(f"{label} contains invalid characters.")

    return raw_str


def _is_dubious_ownership(stderr_text: str) -> bool:
    """Return True if Git stderr indicates a safe.directory ownership error."""
    return "dubious ownership" in stderr_text.lower()


def _is_empty_repo_error(stderr_text: str) -> bool:
    """Return True if Git stderr indicates HEAD has no commits yet."""
    lowered = stderr_text.lower()
    return (
        "does not have any commits yet" in lowered
        or "bad default revision" in lowered
        or "bad revision 'head'" in lowered
        or "unknown revision" in lowered
    )


def _run_git(repo_path: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    """Execute a read-only Git command with strict NFR-04.2 subprocess controls."""
    cmd = [
        "git",
        "-C",
        str(repo_path),
        "--no-pager",
        "-c",
        "log.showSignature=false",
        "-c",
        "i18n.logOutputEncoding=UTF-8",
        *args,
    ]
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"

    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=False,
            shell=False,
            timeout=GIT_TIMEOUT_SECONDS,
            env=env,
            check=False,
        )
    except FileNotFoundError as exc:
        logger.error("Git executable not found on PATH: %s", exc)
        raise CollectorError(
            "Git was not found on PATH. Please install Git and try again."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        logger.warning("Git command timed out after %ss: %s", GIT_TIMEOUT_SECONDS, exc)
        raise CollectorError(
            "Git command timed out while reading the repository."
        ) from exc
    except OSError as exc:
        logger.error("OS error executing Git command: %s", exc)
        raise CollectorError("Unable to run Git on this repository.") from exc


def _parse_iso_datetime(
    raw_timestamp: str,
    context: str,
    *,
    allow_naive: bool = True,
) -> datetime:
    """Parse an ISO-8601 timestamp string into a timezone-aware ``datetime``."""
    text = raw_timestamp.strip()
    if not text:
        raise CollectorError(f"{context} timestamp is missing.")
    # Python 3.10 fromisoformat does not accept a trailing 'Z'.
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        logger.warning("Invalid ISO-8601 %s timestamp %r: %s", context, raw_timestamp, exc)
        raise CollectorError(f"Failed to parse {context} timestamp.") from exc
    if parsed.tzinfo is None:
        if not allow_naive:
            raise CollectorError(f"{context} timestamp must include a UTC offset.")
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _parse_iso_utc(raw_timestamp: str) -> tuple[str, str]:
    """Parse an ISO-8601 timestamp and return ``(timestamp_utc, date_utc)``."""
    utc_dt = _parse_iso_datetime(raw_timestamp, "commit").astimezone(timezone.utc)
    return utc_dt.isoformat(), utc_dt.date().isoformat()


def _raise_git_failure(
    proc: subprocess.CompletedProcess[bytes],
    repo_path: Path,
    command_label: str,
    fallback_message: str,
    *,
    check_empty: bool = False,
) -> NoReturn:
    """Log Git stderr details and raise a user-safe ``CollectorError``."""
    stderr_text = proc.stderr.decode("utf-8", errors="replace").strip()
    logger.warning("git %s failed for %s: %s", command_label, repo_path, stderr_text)
    if _is_dubious_ownership(stderr_text):
        raise CollectorError(
            "Git blocked access due to dubious ownership. "
            "Run: git config --global --add safe.directory <path>"
        )
    if check_empty and _is_empty_repo_error(stderr_text):
        raise CollectorError("Repository has no commits yet.")
    raise CollectorError(fallback_message)


def _strip_git_trailing_newline(raw_message: str) -> str:
    """Strip only the single trailing newline Git appends to ``%B``."""
    if raw_message.endswith("\r\n"):
        return raw_message[:-2]
    if raw_message.endswith("\n"):
        return raw_message[:-1]
    return raw_message


def validate_repo_path(raw: str | os.PathLike[str]) -> Path:
    """Validate that ``raw`` resolves to an existing local Git repository directory.

    Normalizes the path with ``Path(raw).resolve(strict=True)``, ensures it is a
    directory, and verifies Git repository membership via ``git rev-parse --git-dir``.
    Raises ``CollectorError`` with a friendly message on any invalid input or
    ``dubious ownership`` error.
    """
    raw_str = _normalize_path_text(raw, "Repository path")

    try:
        resolved = Path(raw_str).resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        logger.warning("Could not resolve repository path: %s", exc)
        raise CollectorError(
            "Repository path does not exist or cannot be accessed."
        ) from exc

    if not resolved.is_dir():
        logger.warning("Repository path is not a directory: %s", resolved)
        raise CollectorError("Repository path must point to a directory.")

    proc = _run_git(resolved, ["rev-parse", "--git-dir"])
    if proc.returncode != 0:
        _raise_git_failure(
            proc,
            resolved,
            "rev-parse",
            "The selected folder is not a valid Git repository.",
        )

    return resolved


def validate_parameters(
    worker_count: int,
    batch_size: int,
    max_commits: int | None = None,
) -> None:
    """Validate execution and extraction parameters against PRD bounds.

    Enforces ``worker_count`` as an ``int`` (non-bool) in ``ALLOWED_WORKER_COUNTS``
    (``{1, 2, 4}``, bounded within ``1..8``), ``batch_size`` in ``1..10000``, and
    optional ``max_commits`` in ``1..100000``. Raises ``CollectorError`` on failure.
    """
    workers = _require_int(worker_count, "worker_count")
    if (
        workers < MIN_WORKERS
        or workers > MAX_WORKERS
        or workers not in ALLOWED_WORKER_COUNTS
    ):
        allowed = ", ".join(str(count) for count in sorted(ALLOWED_WORKER_COUNTS))
        raise CollectorError(f"worker_count must be one of: {allowed}.")

    batch = _require_int(batch_size, "batch_size")
    if batch < MIN_BATCH_SIZE or batch > MAX_BATCH_SIZE:
        raise CollectorError(
            f"batch_size must be between {MIN_BATCH_SIZE} and {MAX_BATCH_SIZE}."
        )

    _validate_max_commits(max_commits)


def collect_commits(
    repo_path: str | os.PathLike[str],
    max_commits: int | None = DEFAULT_MAX_COMMITS,
) -> list[CommitRecord]:
    """Extract commits reachable from ``HEAD`` (including merges) via ``git log``.

    Validates ``repo_path`` and ``max_commits`` before invoking Git, decodes UTF-8
    bytes explicitly, converts ``%aI`` author timestamps to UTC, and omits author
    emails. Raises ``CollectorError`` on invalid input, empty repositories, or
    Git execution/parsing failures.
    """
    validated_repo = validate_repo_path(repo_path)
    validated_limit = _validate_max_commits(max_commits)

    git_args = ["log", "HEAD", "-z", f"--format={_LOG_FORMAT}"]
    if validated_limit is not None:
        git_args.extend(["-n", str(validated_limit)])
    git_args.append("--")

    proc = _run_git(validated_repo, git_args)
    if proc.returncode != 0:
        _raise_git_failure(
            proc,
            validated_repo,
            "log",
            "Failed to read commit history from the repository.",
            check_empty=True,
        )

    raw_text = proc.stdout.decode("utf-8", errors="replace")
    if not raw_text or not raw_text.strip("\x00"):
        raise CollectorError("Repository has no commits yet.")

    if raw_text.endswith("\x00"):
        raw_text = raw_text[:-1]

    records: list[CommitRecord] = []
    for entry in raw_text.split("\x00"):
        parts = entry.split(_FIELD_SEPARATOR, 3)
        if len(parts) != 4:
            logger.error("Malformed git log record with %d fields.", len(parts))
            raise CollectorError("Failed to parse commit history from Git output.")

        sha, author, raw_timestamp, raw_message = parts
        if not sha:
            logger.error("Encountered git log record with empty SHA.")
            raise CollectorError("Failed to parse commit history from Git output.")

        timestamp_utc, date_utc = _parse_iso_utc(raw_timestamp)
        message = _strip_git_trailing_newline(raw_message)
        records.append(
            CommitRecord(
                sha=sha,
                author=author,
                timestamp=timestamp_utc,
                date_utc=date_utc,
                message=message,
            )
        )

    return records


def load_sample_commits(
    path: str | os.PathLike[str] | None = None,
) -> list[CommitRecord]:
    """Load and validate synthetic ``CommitRecord`` fixtures from JSON.

    When ``path`` is ``None``, loads ``data/sample_commits.json`` resolved relative
    to this package rather than the current working directory. Validates schema
    and raises ``CollectorError`` on missing, unreadable, or malformed data.
    """
    if path is None:
        target = _DEFAULT_SAMPLE_PATH
    else:
        raw_str = _normalize_path_text(path, "Sample file path")
        try:
            target = Path(raw_str).resolve(strict=True)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("Could not resolve sample commits path: %s", exc)
            raise CollectorError("Sample commits file could not be found.") from exc

    if not target.is_file():
        logger.warning("Sample commits path is not a file: %s", target)
        raise CollectorError("Sample commits file could not be found.")

    try:
        raw_content = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("Failed reading sample commits file %s: %s", target, exc)
        raise CollectorError("Sample commits file could not be read.") from exc

    try:
        payload = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        logger.warning("Invalid JSON in sample commits file %s: %s", target, exc)
        raise CollectorError("Sample commits file contains invalid JSON.") from exc

    if not isinstance(payload, list) or not payload:
        raise CollectorError(
            "Sample commits file must contain a non-empty list of records."
        )

    records: list[CommitRecord] = []
    for idx, item in enumerate(payload):
        if not isinstance(item, dict):
            raise CollectorError(
                f"Sample commit at index {idx} must be a JSON object."
            )
        if set(item.keys()) != _REQUIRED_SAMPLE_KEYS:
            raise CollectorError(
                f"Sample commit at index {idx} has invalid or missing fields."
            )
        for key in _REQUIRED_SAMPLE_KEYS:
            if not isinstance(item[key], str):
                raise CollectorError(
                    f"Sample commit field '{key}' at index {idx} must be a string."
                )

        sha = item["sha"]
        if len(sha) != 40 or not all(ch in _HEX_CHARS for ch in sha):
            raise CollectorError(
                f"Sample commit SHA at index {idx} must be a 40-character hex string."
            )

        parsed_ts = _parse_iso_datetime(
            item["timestamp"],
            f"sample commit {idx}",
            allow_naive=False,
        )
        if parsed_ts.utcoffset() != timedelta(0):
            raise CollectorError(
                f"Sample commit timestamp at index {idx} must be in UTC."
            )

        expected_date = parsed_ts.date().isoformat()
        if item["date_utc"] != expected_date:
            raise CollectorError(
                f"Sample commit date_utc at index {idx} does not match UTC timestamp."
            )

        records.append(
            CommitRecord(
                sha=sha,
                author=item["author"],
                timestamp=item["timestamp"],
                date_utc=item["date_utc"],
                message=item["message"],
            )
        )

    return records
