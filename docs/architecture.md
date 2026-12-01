# TetoCommit System Architecture

Owner: **Gilbert** (Coordinator & Integrator)  
Reference: `docs/prd.md` (`DEC-01`–`DEC-05`, `FR-01`–`FR-09`, `NFR-01`–`NFR-07`)

## 1. High-Level Overview

TetoCommit is a single-machine Python + Dash application running primarily on **Windows** (`multiprocessing` with `spawn`) that simulates distributed commit analysis across configurable virtual worker processes (`sequential`, `1`, `2`, `4` workers).

```mermaid
flowchart LR
    Repo["Local Git Repo\n(outside app dir)"] --> Collector["collector.py\n(Louis)"]
    Collector -->|"list[CommitRecord]"| Coordinator["workers.py\n(Edbert)"]
    Coordinator -->|"list[Task]\n(pickled via spawn)"| Pool["ProcessPoolExecutor\n1 / 2 / 4 workers"]
    Pool -->|"analyze_records()"| Analyzer["analyzer.py\n(Kindy)"]
    Analyzer -->|"list[WorkerResult]"| Merge["merge_partial_summaries()\n(idempotent)"]
    Merge -->|"AnalysisSummary"| UI["app.py + charts.py\n(Jessica)"]
    Coordinator --- Metrics["metrics.py + benchmark.py\n(Ethan)"]
    Metrics -->|"list[BenchmarkResult]"| UI
    Merge --> Exporter["exporter.py\n(Jhonson)"]
    Metrics --> Exporter
    Exporter -->|"Sanitized CSV"| Results["results/*.csv"]
```

## 2. Package Layout (`DEC-01`)

- `app.py` — Thin Dash entry point (layout + callbacks, bound to `127.0.0.1`, `debug=False`).
- `tetocommit/models.py` — Shared `@dataclass` contracts and validation bounds.
- `tetocommit/collector.py` — Safe `git log` extraction and repository path validation.
- `tetocommit/analyzer.py` — Commit activity/message counting and idempotent summary merging.
- `tetocommit/workers.py` — Batch creation and sequential/parallel `ProcessPoolExecutor` coordinator.
- `tetocommit/metrics.py` — Throughput, speedup, efficiency, and `psutil` parent+child resource sampling.
- `tetocommit/benchmark.py` — Controlled `4 modes x 5 repetitions` runner + CLI (`python -m tetocommit.benchmark`).
- `tetocommit/exporter.py` — Formula-injection-safe CSV export.
- `tetocommit/charts.py` — Colorblind-safe Plotly figure builders.

## 3. Shared Data Contracts (`tetocommit/models.py`)

All cross-module and cross-process payloads are plain `@dataclass` types containing only primitives and standard containers (`str`, `int`, `float`, `bool`, `list`, `dict`) so they pickle safely on Windows `spawn` (`NFR-04.10`):

| Model | Purpose | Key Invariants |
|---|---|---|
| `CommitRecord` | Normalized commit metadata | **No `email` field** (`NFR-04.6`). `date_utc` derived from `%aI` in UTC (`DEC-04`). Full message `%B`. |
| `Task` | Disjoint unit of work | `sum(len(t.records) for t in tasks) == len(records)`. |
| `PartialSummary` | Counts for one `Task` | `sum(by_author.values()) == total_commits == sum(by_date.values())`. |
| `WorkerResult` | Batch outcome + PID + timing | `summary` **must be `None`** when `error` is not `None`. |
| `AnalysisSummary` | Final merged repository summary | `parallel_summary == sequential_summary` for all fields (`NFR-01`). |
| `BenchmarkResult` | One benchmark repetition row | `elapsed_seconds` measures processing only (excludes Git extraction). |

## 4. Inter-Module Contracts

| Module (Owner) | Public Functions / Classes | Input Bounds & Error Contract |
|---|---|---|
| `collector.py` (Louis) | `validate_repo_path(raw_path) -> Path`<br>`extract_commits(repo_path, max_commits=50000) -> list[CommitRecord]` | `max_commits` in `1..100000`; raises `ValueError` with user-friendly message on invalid path or `dubious ownership`. |
| `analyzer.py` (Kindy) | `classify_message(message) -> str`<br>`tokenize_message(message) -> list[str]`<br>`analyze_records(records) -> PartialSummary`<br>`merge_partial_summaries(results) -> AnalysisSummary` | Categories: `feat`, `fix`, `docs`, `other` (case-insensitive). Merge tracks `seen_batch_ids: set[int]` and rejects/flags failed batches instead of fabricating counts. |
| `workers.py` (Edbert) | `create_batches(records, batch_size, job_id) -> list[Task]`<br>`run_sequential(records, batch_size)`<br>`run_parallel(records, workers, batch_size)` | `batch_size` in `1..10000`; `workers` in `1..8` (presets `1, 2, 4`). Pool is created and shut down per run. |
| `metrics.py` (Ethan) | `compute_throughput(...)`, `compute_speedup(...)`, `compute_efficiency(...)`, `ResourceSampler` | `ResourceSampler` aggregates parent + all child processes via `psutil`. |
| `benchmark.py` (Ethan) | `run_benchmarks(records, batch_size, repetitions=5, worker_counts=(1,2,4))` | Uses identical in-memory `records` across all 20 runs; verifies `matches_sequential == True`; zero `time.sleep()`. |
| `exporter.py` (Jhonson) | `sanitize_csv_cell(value) -> str`<br>`export_summary_csv(...)`, `export_benchmarks_csv(...)` | Prefixes string cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` (including after leading whitespace) with `'`. |
| `charts.py` & `app.py` (Jessica) | `build_*_chart(...)`, `create_app()` | 3 views (*Analysis*, *Workers*, *Benchmarks*); `dcc.Loading`; no raw HTML. |

## 5. Windows `spawn` Execution & IPC Rules (`NFR-03`, `RISK-02`)

1. **No top-level execution** anywhere inside `tetocommit/`. Entry points (`app.py`, `tetocommit/benchmark.py`) must guard startup under `if __name__ == "__main__":`.
2. **Per-run pool lifecycle:** `workers.py` opens and closes `ProcessPoolExecutor(max_workers=workers)` inside each `run_parallel()` call so Dash callbacks never leak zombie worker processes.
3. **Plain payloads only:** Never pass live Git handles, file descriptors, `subprocess` objects, or Dash components to worker processes.
4. **Honest timing (`NFR-02`, `NFR-07`):** Git extraction runs once before benchmarking and is timed separately. Processing `elapsed_seconds` includes process spawning, IPC pickling, worker execution, and serial aggregation. No artificial delays are permitted.

## 6. Security & Privacy Boundaries (`NFR-04`)

- **Path & parameter validation (`NFR-04.1`):** Normalize via `Path(raw).resolve(strict=True)`, verify `is_dir()` and `git rev-parse --git-dir`, and enforce numeric bounds from `models.py`.
- **Safe subprocess (`NFR-04.2`):** Always pass argument lists (`["git", "-C", str(repo_path), "--no-pager", ...]`), never `shell=True`, with `timeout=60` and `GIT_TERMINAL_PROMPT=0`.
- **CSV sanitization (`NFR-04.3`):** Escape formula prefixes in `exporter.py`.
- **Dash hardening (`NFR-04.4`, `NFR-04.5`, `NFR-04.9`):** Bind to `127.0.0.1`, default `debug=False`, forbid `dangerously_allow_html=True`, log tracebacks internally while showing concise UI error messages.
- **Privacy (`NFR-04.6`):** Extract `%aN` only; never collect or export `%ae`.

## 7. Team Integration Workflow

1. Every teammate works on `feature/<name>-<module>` branched from `main`.
2. Every PR requires at least one peer review verifying PRD compliance, unit tests, and zero copied GPL-3.0 code (`RISK-05`, `RISK-07`).
3. Out-of-scope features (PostgreSQL, Docker, auto-clone, PDF export, artificial delays) are blocked during PR review.
