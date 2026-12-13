"""Reusable Qt background-job infrastructure for responsive UI operations."""
from __future__ import annotations

import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from core.logger import get_logger

logger = get_logger("quillora.workers")


class TaskSignals(QObject):
    started = Signal()
    progress = Signal(int, str)
    succeeded = Signal(object)
    failed = Signal(str, str)
    finished = Signal()


class TaskRunnable(QRunnable):
    """Run a callable away from the GUI thread and report every outcome."""

    def __init__(self, function: Callable[..., Any], *args: Any, **kwargs: Any):
        super().__init__()
        self.setAutoDelete(True)
        self.function = function
        self.args = args
        self.kwargs = kwargs
        self.signals = TaskSignals()

    @Slot()
    def run(self) -> None:
        self.signals.started.emit()
        try:
            result = self.function(*self.args, **self.kwargs)
        except Exception as exc:  # worker boundary: never crash the process
            detail = traceback.format_exc()
            logger.exception("Background task failed")
            self.signals.failed.emit(str(exc), detail)
        else:
            self.signals.succeeded.emit(result)
        finally:
            self.signals.finished.emit()


class TaskRunner(QObject):
    """Owns active jobs and keeps QRunnable signal objects alive."""

    job_started = Signal(str)
    job_progress = Signal(str, int, str)
    job_succeeded = Signal(str, object)
    job_failed = Signal(str, str, str)
    job_finished = Signal(str)

    def __init__(self, parent: QObject | None = None, max_threads: int = 3):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max(1, int(max_threads)))
        self._jobs: dict[str, TaskRunnable] = {}

    def submit(self, job_id: str, function: Callable[..., Any],
               *args: Any, **kwargs: Any) -> None:
        if job_id in self._jobs:
            raise ValueError(f"A job with id {job_id!r} is already running.")
        task = TaskRunnable(function, *args, **kwargs)
        self._jobs[job_id] = task
        task.signals.started.connect(lambda jid=job_id: self.job_started.emit(jid))
        task.signals.progress.connect(
            lambda value, message, jid=job_id:
                self.job_progress.emit(jid, value, message)
        )
        task.signals.succeeded.connect(
            lambda result, jid=job_id: self.job_succeeded.emit(jid, result)
        )
        task.signals.failed.connect(
            lambda error, detail, jid=job_id:
                self.job_failed.emit(jid, error, detail)
        )
        task.signals.finished.connect(lambda jid=job_id: self._finish(jid))
        self.pool.start(task)

    @Slot(str)
    def _finish(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)
        self.job_finished.emit(job_id)

    def active_job_ids(self) -> tuple[str, ...]:
        return tuple(self._jobs)

    def wait_for_done(self, timeout_ms: int = -1) -> bool:
        return self.pool.waitForDone(timeout_ms)
