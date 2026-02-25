# -*- coding: utf-8 -*-
"""
celery_worker.py — Bonus: Queue Worker Model (Celery + Redis)
─────────────────────────────────────────────────────────────
Upgrades the system from a blocking synchronous handler to a
true queue-worker architecture:

  ┌──────────────┐   POST /analyze/async   ┌─────────────┐
  │  FastAPI API │ ──────────────────────► │ Redis Queue │
  │  (returns    │                         │  (broker)   │
  │   job_id)    │ ◄── GET /jobs/{job_id}  └──────┬──────┘
  └──────────────┘                                │
                                                  ▼
                                         ┌─────────────────┐
                                         │  Celery Worker  │
                                         │  (runs crew AI) │
                                         └────────┬────────┘
                                                  │
                                                  ▼
                                         ┌─────────────────┐
                                         │  SQLite / DB    │
                                         │  (stores result)│
                                         └─────────────────┘

Quick start:
  # 1. Start Redis (Docker)
  docker run -d -p 6379:6379 redis:alpine

  # 2. Start the Celery worker
  celery -A celery_worker worker --loglevel=info --concurrency=4

  # 3. Start the FastAPI server
  uvicorn main:app --reload

  # 4. Submit a job via the async endpoint
  curl -X POST http://localhost:8000/analyze/async \\
       -F "file=@data/sample.pdf" \\
       -F "query=Summarise Q2 revenue trends"
"""

import os
import time

from celery import Celery
from dotenv import load_dotenv

load_dotenv()

# ── Celery app setup ─────────────────────────────────────────────────────────
REDIS_URL: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "financial_analyzer",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # One task at a time per worker process — AI crew jobs are CPU/network heavy.
    worker_prefetch_multiplier=1,
    # Keep results for 24 hours so the API can poll them.
    result_expires=86_400,
)


# ── Celery task ───────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="financial_analyzer.analyze_document",
    max_retries=3,
    default_retry_delay=60,  # seconds between retry attempts
)
def analyze_document_task(
    self,
    query: str,
    file_path: str,
    job_id: str | None = None,
) -> dict:
    """Celery task: run the CrewAI financial analysis in a background worker.

    Args:
        query:     The user's analysis question / focus area.
        file_path: Path to the uploaded PDF on the worker's filesystem.
        job_id:    Optional correlation ID for tracing.

    Returns:
        dict with keys: status, job_id, analysis, processing_time_seconds.
    """
    self.update_state(
        state="PROCESSING",
        meta={"status": "CrewAI agents are analysing the document…"},
    )

    start = time.perf_counter()
    try:
        # Import here to avoid circular imports at module load time.
        from main import run_crew

        result = run_crew(query=query, file_path=file_path)
        elapsed = round(time.perf_counter() - start, 2)

        # Persist to database when available.
        try:
            from database import SessionLocal, save_result
            import os as _os

            db = SessionLocal()
            try:
                save_result(
                    db,
                    query=query,
                    filename=_os.path.basename(file_path),
                    analysis=str(result),
                    processing_time=elapsed,
                )
            finally:
                db.close()
        except Exception:
            pass  # DB persistence is best-effort; don't fail the task over it.

        return {
            "status": "success",
            "job_id": job_id,
            "analysis": str(result),
            "processing_time_seconds": elapsed,
        }

    except Exception as exc:
        elapsed = round(time.perf_counter() - start, 2)
        # Retry up to max_retries times with exponential back-off.
        raise self.retry(
            exc=exc,
            countdown=self.default_retry_delay * (2 ** self.request.retries),
        )
