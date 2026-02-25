from fastapi import FastAPI, File, UploadFile, Form, HTTPException
import os
import uuid
import asyncio

from crewai import Crew, Process
from agents import financial_analyst
# BUG-FIX 6 & 7: The original code imported `analyze_financial_document` from
# task.py and then immediately re-defined a FastAPI handler with the EXACT same
# name (`async def analyze_financial_document`).  Python's module namespace
# means the endpoint function overwrote the crewai Task object, so when
# run_crew tried to use it as a task it received a coroutine function instead,
# causing a TypeError at runtime.
# Fix: rename the FastAPI endpoint handler to `analyze_document_endpoint` so
# the crewai Task object imported from task.py is never shadowed.
from task import analyze_financial_document      # crewai Task — name preserved

app = FastAPI(
    title="Financial Document Analyzer",
    description="AI-powered financial document analysis using CrewAI agents.",
    version="1.0.0",
)


def run_crew(query: str, file_path: str = "data/sample.pdf"):
    """Assemble and run the CrewAI crew for financial document analysis.

    BUG-FIX 8: The original function accepted `file_path` as a parameter but
    never forwarded it to `crew.kickoff()`.  The tasks use `{file_path}` for
    interpolation, so without passing it the agents had no idea which document
    to open — every run silently fell back to the default placeholder path.
    Fix: include `file_path` in the `inputs` dict passed to kickoff().
    """
    financial_crew = Crew(
        agents=[financial_analyst],
        tasks=[analyze_financial_document],
        process=Process.sequential,
    )

    # Both {query} and {file_path} are interpolated into task descriptions.
    result = financial_crew.kickoff(inputs={"query": query, "file_path": file_path})
    return result


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "message": "Financial Document Analyzer API is running",
        "version": "1.0.0",
        "docs": "/docs",
    }


# BUG-FIX 6 (continued): renamed from `analyze_financial_document` to
# `analyze_document_endpoint` to avoid shadowing the crewai Task import.
@app.post("/analyze")
async def analyze_document_endpoint(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
):
    """Upload a PDF financial document and receive an AI-powered analysis.

    Args:
        file: PDF file to analyse.
        query: Natural-language question or focus area for the analysis.

    Returns:
        JSON object with `status`, `query`, `analysis`, and `file_processed`.
    """
    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"

    try:
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)

        # Save uploaded file
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # Sanitise query — treat blank string the same as omitted
        if not query or not query.strip():
            query = "Analyze this financial document for investment insights"

        # Run the crew with both query and file_path (BUG-FIX 8 applied here)
        response = run_crew(query=query.strip(), file_path=file_path)

        return {
            "status": "success",
            "query": query,
            "analysis": str(response),
            "file_processed": file.filename,
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing financial document: {str(e)}",
        )

    finally:
        # Clean up uploaded file regardless of success or failure
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass  # Non-critical — temp file cleanup failure is acceptable


# ── Bonus: async queue-based endpoints (Celery + Redis) ──────────────────────
# These endpoints return immediately with a job_id; the heavy crew work is
# handled by a background Celery worker (see celery_worker.py).

@app.post("/analyze/async")
async def analyze_document_async(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
):
    """Submit a document for background analysis. Returns a job_id immediately.

    Poll GET /jobs/{job_id} to retrieve the result when ready.
    Requires Redis and a running Celery worker (see README for setup).
    """
    try:
        from celery_worker import analyze_document_task
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="Queue worker not available. Install celery[redis] and start Redis.",
        )

    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"

    os.makedirs("data", exist_ok=True)
    with open(file_path, "wb") as f:
        f.write(await file.read())

    if not query or not query.strip():
        query = "Analyze this financial document for investment insights"

    task = analyze_document_task.delay(
        query=query.strip(),
        file_path=file_path,
        job_id=file_id,
    )

    return {
        "status": "queued",
        "job_id": task.id,
        "message": "Analysis submitted. Poll /jobs/{job_id} for the result.",
    }


@app.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Retrieve the status or result of a queued analysis job."""
    try:
        from celery_worker import celery_app
        from celery.result import AsyncResult
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="Queue worker not available.",
        )

    result: AsyncResult = celery_app.AsyncResult(job_id)
    if result.state == "PENDING":
        return {"job_id": job_id, "status": "pending"}
    if result.state == "PROCESSING":
        return {"job_id": job_id, "status": "processing", "meta": result.info}
    if result.state == "SUCCESS":
        return {"job_id": job_id, "status": "success", "result": result.result}
    if result.state == "FAILURE":
        return {"job_id": job_id, "status": "failed", "error": str(result.result)}
    return {"job_id": job_id, "status": result.state}


# ── Bonus: database history endpoints ────────────────────────────────────────

@app.get("/history")
async def get_analysis_history(limit: int = 20):
    """Return the most recent analysis results stored in the database."""
    try:
        from database import SessionLocal, list_results

        db = SessionLocal()
        try:
            records = list_results(db, limit=limit)
            return {"results": [r.to_dict() for r in records]}
        finally:
            db.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history/{result_id}")
async def get_analysis_result(result_id: str):
    """Retrieve a single stored analysis result by its ID."""
    try:
        from database import SessionLocal, get_result

        db = SessionLocal()
        try:
            record = get_result(db, result_id)
            if not record:
                raise HTTPException(status_code=404, detail="Result not found.")
            return record.to_dict()
        finally:
            db.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    # reload=False in production; set to True only during local development
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)