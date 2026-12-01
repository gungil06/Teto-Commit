"""Execution metrics and psutil CPU/memory resource sampling (Owner: Ethan)."""

from __future__ import annotations


def compute_throughput(total_commits: int, elapsed_seconds: float) -> float:
    """Return commits processed per second."""
    raise NotImplementedError("Owned by Ethan (FR-06).")


def compute_speedup(sequential_seconds: float, parallel_seconds: float) -> float:
    """Return T_sequential / T_parallel."""
    raise NotImplementedError("Owned by Ethan (FR-06).")


def compute_efficiency(speedup: float, workers: int) -> float:
    """Return speedup / workers."""
    raise NotImplementedError("Owned by Ethan (FR-06).")


class ResourceSampler:
    """Samples parent + child process CPU (%) and RSS memory (MB) via psutil."""

    def start(self) -> None:
        """Begin sampling current process and its child workers."""
        raise NotImplementedError("Owned by Ethan (FR-06).")

    def stop(self) -> dict[str, float]:
        """Stop sampling and return cpu_percent_avg, cpu_percent_peak, memory_mb_peak."""
        raise NotImplementedError("Owned by Ethan (FR-06).")
