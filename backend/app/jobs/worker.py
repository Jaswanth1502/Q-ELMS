"""Background worker. Claims queued runs from the database, one at a time.

Usage: python -m app.jobs.worker
Several workers can run side by side: a claimed row is locked, and others skip it.
"""

import logging
import signal
import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import new_session
from app.core.errors import AppError
from app.models import OptimisationRun
from app.models.enums import RunStatus
from app.services.execution import execute

logger = logging.getLogger("qelms.worker")
MAX_ATTEMPTS = 2
HEARTBEAT_SECONDS = 1.0
SessionFactory = Callable[[], AbstractContextManager[Session]]


def recover_stale_runs(db: Session) -> None:
    """Requeue runs whose worker died, or fail them after the last attempt."""
    cutoff = datetime.now(UTC) - timedelta(seconds=get_settings().worker_stale_seconds)
    stale = select(OptimisationRun).where(
        OptimisationRun.status == RunStatus.RUNNING, OptimisationRun.heartbeat_at < cutoff
    )
    for run in db.scalars(stale.with_for_update(skip_locked=True)):
        if run.cancel_requested:
            run.status, run.stage, run.finished_at = RunStatus.CANCELLED, "Cancelled", datetime.now(UTC)
        elif run.attempts >= MAX_ATTEMPTS:
            run.status, run.stage, run.finished_at = RunStatus.FAILED, "Failed", datetime.now(UTC)
            run.message = "The worker stopped twice while solving this run."
        else:
            run.status, run.stage, run.progress = RunStatus.QUEUED, "Requeued after a worker stopped", 0
    db.commit()


def claim_next(db: Session) -> int | None:
    run = db.scalar(
        select(OptimisationRun)
        .where(OptimisationRun.status == RunStatus.QUEUED)
        .order_by(OptimisationRun.created_at, OptimisationRun.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if run is None:
        db.rollback()
        return None
    now = datetime.now(UTC)
    run.status, run.stage, run.progress = RunStatus.RUNNING, "Starting", 1
    run.started_at = run.heartbeat_at = now
    run.attempts += 1
    db.commit()
    return run.id


class Heartbeat(threading.Thread):
    """Writes progress and liveness, and notices cancellation, while the solver is busy."""

    def __init__(self, run_id: int, sessions: SessionFactory):
        super().__init__(daemon=True)
        self.run_id, self.sessions = run_id, sessions
        self.progress, self.stage = 1, "Starting"
        self.cancelled, self.finished = threading.Event(), threading.Event()

    def report(self, progress: int, stage: str) -> None:
        self.progress, self.stage = max(self.progress, min(progress, 99)), stage[:120]

    def beat(self) -> None:
        with self.sessions() as db:
            cancel = db.scalar(
                update(OptimisationRun)
                .where(OptimisationRun.id == self.run_id)
                .values(progress=self.progress, stage=self.stage, heartbeat_at=datetime.now(UTC))
                .returning(OptimisationRun.cancel_requested)
            )
            db.commit()
        # No row means that the run was deleted.
        if cancel is None or cancel:
            self.cancelled.set()

    def run(self) -> None:
        while not self.finished.wait(HEARTBEAT_SECONDS):
            try:
                self.beat()
            except Exception:
                logger.exception("Heartbeat for run %s failed", self.run_id)

    def stop(self) -> None:
        self.finished.set()
        self.join()


def process(run_id: int, sessions: SessionFactory = new_session) -> None:
    heartbeat = Heartbeat(run_id, sessions)
    heartbeat.start()
    logger.info("Run %s started", run_id)
    try:
        with sessions() as db:
            run = db.get(OptimisationRun, run_id)
            if run is None:
                return
            try:
                status, message = execute(db, run, heartbeat.report, heartbeat.cancelled)
            except AppError as exc:
                db.rollback()
                status, message = RunStatus.FAILED, exc.message
            except Exception:
                logger.exception("Run %s failed", run_id)
                db.rollback()
                status, message = RunStatus.FAILED, "The solver stopped because of an internal error."
            # Stop the heartbeat first, so that it cannot overwrite the final state.
            heartbeat.stop()
            stage = {RunStatus.COMPLETED: "Finished", RunStatus.INFEASIBLE: "No feasible plan"}.get(
                status, status.value.capitalize()
            )
            db.execute(
                update(OptimisationRun)
                .where(OptimisationRun.id == run_id)
                .values(status=status, message=message, stage=stage, progress=100,
                        finished_at=datetime.now(UTC))
            )  # fmt: skip
            db.commit()
            logger.info("Run %s finished: %s", run_id, status.value)
    finally:
        heartbeat.stop()


def run_pending(sessions: SessionFactory = new_session) -> bool:
    """Process one queued run. Returns False when the queue is empty."""
    with sessions() as db:
        recover_stale_runs(db)
        run_id = claim_next(db)
    if run_id is None:
        return False
    process(run_id, sessions)
    return True


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    logger.info("Worker ready")
    while not stop.is_set():
        try:
            busy = run_pending()
        except Exception:
            logger.exception("Worker loop error")
            busy = False
        if not busy:
            stop.wait(settings.worker_poll_seconds)


if __name__ == "__main__":
    main()
