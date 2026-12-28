import logging
from threading import Event, Thread

from flask import Flask

from services.batch_scoring_service import score_expired_open_jobs


logger = logging.getLogger(__name__)
_EXTENSION_KEY = "expired_job_scoring_scheduler"


def start_expired_job_scheduler(app: Flask) -> Thread | None:
    if not app.config.get("EXPIRED_JOB_SCORER_ENABLED", True):
        return None

    existing = app.extensions.get(_EXTENSION_KEY)
    if existing and existing["thread"].is_alive():
        return existing["thread"]

    stop_event = Event()
    interval = app.config["EXPIRED_JOB_SCORER_INTERVAL_SECONDS"]

    def run() -> None:
        while not stop_event.is_set():
            try:
                with app.app_context():
                    score_expired_open_jobs()
            except Exception:
                logger.exception("Expired-job scoring cycle failed")
            if stop_event.wait(interval):
                break

    thread = Thread(target=run, name="expired-job-scoring", daemon=True)
    app.extensions[_EXTENSION_KEY] = {"thread": thread, "stop_event": stop_event}
    thread.start()
    return thread


def stop_expired_job_scheduler(app: Flask, timeout: float = 5.0) -> None:
    scheduler = app.extensions.get(_EXTENSION_KEY)
    if not scheduler:
        return
    scheduler["stop_event"].set()
    scheduler["thread"].join(timeout=timeout)
    if not scheduler["thread"].is_alive():
        app.extensions.pop(_EXTENSION_KEY, None)
