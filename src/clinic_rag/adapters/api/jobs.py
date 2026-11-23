"""In-memory job manager backing long evaluation and experiment runs (T15).

Jobs run in a small thread pool. Their event log is kept in memory with a
condition variable so several SSE subscribers can replay from the beginning and
then follow progress; the durable summary of each run is written to SQLite by
the route that owns it. A job always ends with a ``done`` or ``error`` event.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

JobStatus = Literal["queued", "running", "done", "failed"]


@dataclass
class Job:
    """One background task and its replayable event log."""

    id: str
    kind: str
    status: JobStatus = "queued"
    progress: float = 0.0
    result: dict[str, Any] | None = None
    error: str | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    condition: threading.Condition = field(default_factory=threading.Condition)
    fn: Callable[[Job], dict[str, Any]] | None = field(default=None, repr=False)

    def emit(self, event: str, data: dict[str, Any] | None = None) -> None:
        """Append one event and wake every subscriber."""
        with self.condition:
            self.events.append({"event": event, "data": data or {}})
            self.condition.notify_all()

    def finish(
        self, *, status: JobStatus, result: dict[str, Any] | None, error: str | None
    ) -> None:
        """Mark the job terminal and emit its final event."""
        with self.condition:
            self.status = status
            self.result = result
            self.error = error
            self.progress = 1.0
        if status == "done":
            self.emit("result", result or {})
            self.emit("done", {})
        else:
            self.emit("error", {"message": error or "job failed"})
            self.emit("done", {})

    def wait(self, timeout: float | None = None) -> bool:
        """Block until the job finishes or ``timeout`` expires."""
        with self.condition:
            return self.condition.wait_for(
                lambda: self.status in {"done", "failed"}, timeout=timeout
            )

    def tail(self, start: int = 0, *, timeout: float | None = None) -> Iterator[dict[str, Any]]:
        """Yield events from ``start``, waiting for new ones until the job ends."""
        index = start
        while True:
            with self.condition:
                if index >= len(self.events):
                    terminal = self.status in {"done", "failed"}
                    if terminal:
                        return
                    self.condition.wait(timeout=timeout)
                batch = list(self.events[index:])
                index = len(self.events)
            if not batch and self.status in {"done", "failed"}:
                return
            yield from batch


class JobManager:
    """Small fixed-size thread pool with an in-memory job registry."""

    def __init__(self, *, workers: int = 2) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []
        self._workers = workers
        self._queue: list[Job] = []
        self._queue_condition = threading.Condition()
        for index in range(max(1, workers)):
            thread = threading.Thread(target=self._worker, name=f"clinic-job-{index}", daemon=True)
            thread.start()
            self._threads.append(thread)

    # ------------------------------------------------------------------ public
    def submit(self, kind: str, fn: Callable[[Job], dict[str, Any]]) -> Job:
        """Enqueue ``fn(job)`` and return the queued job immediately."""
        job = Job(id=f"job_{uuid.uuid4().hex[:16]}", kind=kind)
        with self._lock:
            self._jobs[job.id] = job
        with self._queue_condition:
            self._queue.append(job)
            self._queue_condition.notify()
        job.fn = fn
        return job

    def get(self, job_id: str) -> Job | None:
        """Return a job by id."""
        with self._lock:
            return self._jobs.get(job_id)

    def list(self, kinds: set[str] | None = None) -> list[Job]:
        """Return known jobs, newest last."""
        with self._lock:
            jobs = list(self._jobs.values())
        if kinds is not None:
            jobs = [job for job in jobs if job.kind in kinds]
        return jobs

    def wait(self, job_id: str, timeout: float | None = 120.0) -> Job | None:
        """Wait for a job to finish and return it (tests and shutdown helpers)."""
        job = self.get(job_id)
        if job is not None:
            job.wait(timeout)
        return job

    # --------------------------------------------------------------- internals
    def _worker(self) -> None:
        while True:
            with self._queue_condition:
                while not self._queue:
                    self._queue_condition.wait()
                job = self._queue.pop(0)
            fn = job.fn
            if fn is None:  # pragma: no cover - submit always sets it
                job.finish(status="failed", result=None, error="job has no callable")
                continue
            with job.condition:
                job.status = "running"
            job.emit("progress", {"done": 0, "total": 1, "label": "iniciando"})
            try:
                result = fn(job)
            except Exception as exc:
                job.finish(status="failed", result=None, error=f"{type(exc).__name__}: {exc}")
            else:
                job.finish(status="done", result=result, error=None)


__all__ = ["FixedIds", "Job", "JobManager", "JobStatus"]


class FixedIds:
    """Id generator that pins run ids to a pre-allocated value (API jobs)."""

    def __init__(self, run_id: str) -> None:
        self._run_id = run_id

    def new_run_id(self) -> str:
        """Return the pre-allocated run id."""
        return self._run_id
