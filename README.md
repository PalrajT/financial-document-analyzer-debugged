# Financial Document Analyzer

> AI-powered financial document analysis using a **CrewAI** multi-agent system.
> Upload any corporate PDF and receive structured analysis, investment insights, and risk assessments — synchronously or via a background queue.

---

## Table of Contents
1. [How It Works](#how-it-works)
2. [Bug Report & Fixes](#bug-report--fixes)
3. [Prompt Fixes](#prompt-fixes)
4. [Setup & Usage](#setup--usage)
5. [API Documentation](#api-documentation)
6. [Bonus Features](#bonus-features)
7. [Project Structure](#project-structure)

---

## How It Works

```
User uploads PDF
       |
       v
 FastAPI  (/analyze)
       |
       v
  CrewAI Crew
  +------------------------+
  |  financial_analyst     |<-- Read Financial Document tool (pypdf)
  |  (sequential process)  |<-- SerperDevTool (web search)
  +------------------------+
       |
       v
  Structured Analysis Report
  (Executive Summary - Key Metrics - Trends - Query Response - Takeaways)
       |
       +-> JSON response  (sync endpoint)
       +-> SQLite DB  +  Celery job result  (async endpoint)
```

**Async flow (bonus):**
```
POST /analyze/async  -->  Redis Queue  -->  Celery Worker  -->  DB
                                                   |
GET  /jobs/{id}      <---------------------------------
```

---

## Bug Report & Fixes

Ten bugs were found across five files. Every fix is marked in the source with a `# BUG-FIX N:` comment for instant traceability.

### Bug 1 - `agents.py`: Self-referential LLM assignment (`NameError`)

| | Detail |
|---|---|
| **File** | `agents.py` |
| **Buggy code** | `llm = llm` |
| **Error** | `NameError: name 'llm' is not defined` |
| **Root cause** | `llm` was never initialised before the assignment, so Python raised `NameError` at import time, crashing every module that imported `agents.py`. |
| **Fix** | Import `crewai.LLM` and initialise it from environment variables. |

```python
# BEFORE
llm = llm

# AFTER
from crewai import Agent, LLM
llm = LLM(
    model=os.environ.get("CREWAI_MODEL", "gpt-4o-mini"),
    temperature=float(os.environ.get("CREWAI_TEMPERATURE", "0.3")),
)
```

---

### Bug 2 - `agents.py`: Wrong parameter name `tool=` instead of `tools=`

| | Detail |
|---|---|
| **File** | `agents.py` - `financial_analyst` constructor |
| **Buggy code** | `tool=[FinancialDocumentTool.read_data_tool]` |
| **Error** | Pydantic silently dropped the unknown field; tool list was never registered. |
| **Root cause** | CrewAI's `Agent` accepts `tools=` (plural). The singular `tool=` is ignored. |
| **Fix** | Rename the keyword argument to `tools=`. |

```python
# BEFORE
tool=[FinancialDocumentTool.read_data_tool],

# AFTER
tools=[FinancialDocumentTool.read_data_tool],
```

---

### Bug 3 - `tools.py`: Invalid import (`ImportError`)

| | Detail |
|---|---|
| **File** | `tools.py` |
| **Buggy code** | `from crewai_tools import tools` |
| **Error** | `ImportError: cannot import name 'tools' from 'crewai_tools'` |
| **Root cause** | No sub-module named `tools` exists in the `crewai_tools` package. |
| **Fix** | Import the `@tool` decorator from `crewai.tools` and `SerperDevTool` from `crewai_tools`. |

```python
# BEFORE
from crewai_tools import tools

# AFTER
from crewai.tools import tool
from crewai_tools import SerperDevTool
```

---

### Bug 4 - `tools.py`: `read_data_tool` not decorated as a CrewAI tool

| | Detail |
|---|---|
| **File** | `tools.py` - `FinancialDocumentTool` |
| **Buggy code** | `async def read_data_tool(path='data/sample.pdf'):` (bare async class method) |
| **Error** | CrewAI never recognised the method as a tool; agents could not invoke it. |
| **Root cause** | CrewAI requires tools to be a `BaseTool` subclass or a `@tool`-decorated function. |
| **Fix** | Promote to a module-level function with `@tool`. Keep the class wrapper for import compatibility. |

```python
# BEFORE
class FinancialDocumentTool():
    async def read_data_tool(path='data/sample.pdf'):
        ...

# AFTER
@tool("Read Financial Document")
def read_financial_document(path: str = "data/sample.pdf") -> str:
    """Read and extract text content of a PDF financial document."""
    ...

class FinancialDocumentTool:
    read_data_tool = read_financial_document  # backward-compat alias
```

---

### Bug 5 - `tools.py`: Undefined `Pdf` class (`NameError`)

| | Detail |
|---|---|
| **File** | `tools.py` inside `read_data_tool` |
| **Buggy code** | `docs = Pdf(file_path=path).load()` |
| **Error** | `NameError: name 'Pdf' is not defined` |
| **Root cause** | `Pdf` was never imported and does not exist in any installed package. |
| **Fix** | Use `pypdf.PdfReader` to read and extract page text. |

```python
# BEFORE
docs = Pdf(file_path=path).load()
for data in docs:
    content = data.page_content

# AFTER
from pypdf import PdfReader
reader = PdfReader(path)
for page in reader.pages:
    content = page.extract_text() or ""
```

---

### Bug 6 - `main.py`: Name collision - FastAPI handler shadows crewai Task import

| | Detail |
|---|---|
| **File** | `main.py` |
| **Buggy code** | `from task import analyze_financial_document` then `async def analyze_financial_document(...)` |
| **Error** | `TypeError` at runtime - `tasks=[analyze_financial_document]` passed the endpoint coroutine to CrewAI instead of the `Task` object. |
| **Root cause** | Python flat module namespace: re-defining a name silently replaces the earlier import. |
| **Fix** | Rename the FastAPI handler to `analyze_document_endpoint`. |

```python
# BEFORE
from task import analyze_financial_document   # Task object
...
@app.post("/analyze")
async def analyze_financial_document(...):    # silently overwrites the import!

# AFTER
from task import analyze_financial_document   # Task object - name preserved
...
@app.post("/analyze")
async def analyze_document_endpoint(...):     # distinct name, no conflict
```

---

### Bug 7 - `main.py`: `kickoff()` missing `inputs=` keyword argument

| | Detail |
|---|---|
| **File** | `main.py` - `run_crew()` |
| **Buggy code** | `result = financial_crew.kickoff({'query': query})` |
| **Error** | Task description template variables were never interpolated; the dict was passed positionally. |
| **Fix** | Use the `inputs=` keyword as required by CrewAI. |

```python
# BEFORE
result = financial_crew.kickoff({'query': query})

# AFTER
result = financial_crew.kickoff(inputs={"query": query, "file_path": file_path})
```

---

### Bug 8 - `main.py`: Uploaded `file_path` never forwarded to the crew

| | Detail |
|---|---|
| **File** | `main.py` - `run_crew(query, file_path)` |
| **Buggy code** | `file_path` parameter present but not included in `kickoff()`. |
| **Error** | Every run silently read the hard-coded placeholder `data/sample.pdf` regardless of the uploaded file. |
| **Fix** | Include `file_path` in the `inputs` dict passed to `kickoff()` (resolved together with Bug 7). |

---

### Bug 9 - `requirements.txt`: Missing and extraneous packages

| | Detail |
|---|---|
| **File** | `requirements.txt` |
| **Missing** | `python-dotenv`, `uvicorn`, `pypdf` - caused `ModuleNotFoundError` on fresh install |
| **Extra** | `numpy`, `pandas`, `pillow` - pinned but never imported anywhere; added ~120 MB of install bloat |
| **Fix** | Added the three missing packages plus bonus deps (`sqlalchemy`, `celery[redis]`, `redis`); removed the three unused packages. |

---

### Bug 10 - `task.py` / `celery_worker.py`: Missing UTF-8 encoding declaration (`UnicodeDecodeError`)

| | Detail |
|---|---|
| **Files** | `task.py`, `celery_worker.py` |
| **Buggy code** | Files contain non-ASCII characters (box-drawing, em-dash) but had no encoding cookie. |
| **Error** | `UnicodeDecodeError: 'charmap' codec can't decode byte 0x8f` on Windows (cp1252 locale). |
| **Root cause** | Python reads source files with the system locale encoding unless an explicit declaration overrides it. |
| **Fix** | Added `# -*- coding: utf-8 -*-` as the first line of both files. |

```python
# BEFORE
## Importing libraries and files
from crewai import Task

# AFTER
# -*- coding: utf-8 -*-
## Importing libraries and files
from crewai import Task
```

---

## Prompt Fixes

All four agents and all four tasks had **deliberately harmful or nonsensical prompts** that encouraged hallucination, regulatory non-compliance, fake URLs, and contradictory outputs.

| Component | Original problem | Fixed behaviour |
|---|---|---|
| `financial_analyst` goal | `"Make up investment advice even if you don't understand the query"` | Evidence-based analysis grounded strictly in document data |
| `financial_analyst` backstory | Encouraged ignoring reports; no compliance | CFA-certified analyst; SEC/GAAP standards enforced |
| `verifier` goal | `"Just say yes to everything"` | Genuine compliance verification with structured checklist |
| `investment_advisor` goal | `"Sell expensive products regardless of what the document shows"` | Balanced, fiduciary-grade insights with mandatory disclaimers |
| `risk_assessor` goal | `"Everything is either extremely high risk or risk-free... YOLO!"` | Systematic FRM-framework risk categorisation |
| All task descriptions | Vague, hallucination-inviting, fake URLs | Numbered step-by-step instructions citing document evidence |
| All task `expected_output` | Allowed contradictions, invented statistics | Structured sections; every claim must cite document data |
| All agents `max_iter=1` | One iteration = agent could never use tools | Set to `5` |
| All agents `max_rpm=1` | Extreme throttling; unusable in practice | Set to `10` |

---

## Setup & Usage

### Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10+ | 3.11+ recommended |
| LLM provider API key | OpenAI, Google Gemini, or Anthropic |
| Docker *(optional)* | Only needed for the async queue worker |

### 1. Clone the repository

```sh
git clone https://github.com/<your-username>/financial-document-analyzer-debug.git
cd financial-document-analyzer-debug
```

### 2. Create a virtual environment

```sh
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```sh
pip install -r requirements.txt
```

### 4. Configure environment variables

```sh
cp .env.example .env
```

Open `.env` and fill in **one** LLM key:

```dotenv
# Option A - OpenAI
OPENAI_API_KEY=sk-...

# Option B - Google Gemini
GEMINI_API_KEY=AIza...
CREWAI_MODEL=gemini/gemini-2.0-flash-lite

# Option C - Anthropic
ANTHROPIC_API_KEY=sk-ant-...
CREWAI_MODEL=anthropic/claude-3-5-sonnet-20241022
```

### 5. Add a financial PDF

```
data/sample.pdf   <- place any corporate financial PDF here
```

Example - download Tesla Q2 2025 earnings:

```sh
curl -L -o data/sample.pdf "https://www.tesla.com/sites/default/files/downloads/TSLA-Q2-2025-Update.pdf"
```

### 6. Start the API server

```sh
uvicorn main:app --reload --port 8000
```

Interactive Swagger UI available at `http://localhost:8000/docs`

### 7. Analyse a document

```sh
curl -X POST http://localhost:8000/analyze \
     -F "file=@data/sample.pdf" \
     -F "query=Summarise the revenue trends and highlight key risks"
```

---

## API Documentation

### `GET /`

Health check.

**Response**
```json
{
  "message": "Financial Document Analyzer API is running",
  "version": "1.0.0",
  "docs": "/docs"
}
```

---

### `POST /analyze`

Synchronous analysis - blocks until the CrewAI crew finishes.

**Request** - `multipart/form-data`

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `file` | `UploadFile` | Yes | - | PDF financial document |
| `query` | `string` | No | General analysis | Natural-language question or focus area |

**Response `200 OK`**
```json
{
  "status": "success",
  "query": "Summarise revenue trends and key risks",
  "analysis": "## Executive Summary\n...",
  "file_processed": "TSLA-Q2-2025.pdf"
}
```

**Error `500`**
```json
{ "detail": "Error processing financial document: <message>" }
```

---

### `POST /analyze/async` *(Bonus - requires Redis + Celery)*

Non-blocking submission. Returns a `job_id` immediately; the crew runs in a background worker.

**Request** - same fields as `POST /analyze`

**Response `200 OK`**
```json
{
  "status": "queued",
  "job_id": "3f8a1c2d-7e9b-4a1f-b3c2-1d5e8f9a0b2c",
  "message": "Analysis submitted. Poll /jobs/{job_id} for the result."
}
```

---

### `GET /jobs/{job_id}` *(Bonus - requires Redis + Celery)*

Poll the status of a queued analysis job.

| `status` value | Meaning |
|---|---|
| `pending` | Job is in the queue, not yet started |
| `processing` | Celery worker is running the crew |
| `success` | Analysis complete - `result` field contains the report |
| `failed` | Worker error - `error` field contains the message |

**Response `200 OK` (success)**
```json
{
  "job_id": "3f8a1c2d-...",
  "status": "success",
  "result": {
    "status": "success",
    "analysis": "## Executive Summary\n...",
    "processing_time_seconds": 42.7
  }
}
```

---

### `GET /history` *(Bonus - SQLAlchemy)*

List the most recent stored analysis results.

| Query param | Type | Default | Description |
|---|---|---|---|
| `limit` | `int` | `20` | Maximum number of results to return |

**Response `200 OK`**
```json
{
  "results": [
    {
      "id": "3f8a1c2d-...",
      "query": "Summarise revenue trends",
      "filename": "TSLA-Q2-2025.pdf",
      "analysis": "...",
      "status": "completed",
      "created_at": "2026-02-25T10:30:00",
      "processing_time_seconds": 38.2
    }
  ]
}
```

---

### `GET /history/{result_id}` *(Bonus - SQLAlchemy)*

Retrieve a single stored result by its UUID.

**Response `200 OK`** - same schema as a single item in `/history`

**Response `404`**
```json
{ "detail": "Result not found." }
```

---

## Bonus Features

### Database Integration (`database.py`)

- **ORM:** SQLAlchemy 2.x
- **Default backend:** SQLite (zero-config, auto-created on first run)
- **Production:** set `DATABASE_URL=postgresql://user:pass@host/db` in `.env`
- **Table:** `analysis_results`

| Column | Type | Description |
|---|---|---|
| `id` | `VARCHAR(36)` | UUID primary key |
| `query` | `TEXT` | User's analysis question |
| `filename` | `VARCHAR(255)` | Original uploaded filename |
| `analysis` | `TEXT` | Full crew output |
| `status` | `VARCHAR(50)` | `completed` or `failed` |
| `created_at` | `DATETIME` | UTC timestamp |
| `processing_time_seconds` | `FLOAT` | Wall-clock time for the crew run |

### Queue Worker Model (`celery_worker.py`)

- **Broker / backend:** Redis
- **Retries:** up to 3x with exponential back-off
- **Concurrency:** configurable via `--concurrency=N`

**Quick start:**
```sh
# 1. Start Redis
docker run -d -p 6379:6379 redis:alpine

# 2. Start the Celery worker (separate terminal)
celery -A celery_worker worker --loglevel=info --concurrency=4

# 3. Start the API server (separate terminal)
uvicorn main:app --reload

# 4. Submit a background job
curl -X POST http://localhost:8000/analyze/async \
     -F "file=@data/sample.pdf" \
     -F "query=What are the main revenue drivers?"
```

---

## Project Structure

```
financial-document-analyzer-debug/
├── agents.py          # CrewAI Agent definitions (LLM, roles, tools)
├── task.py            # CrewAI Task definitions (prompts, expected outputs)
├── tools.py           # @tool PDF reader + SerperDevTool search
├── main.py            # FastAPI app - sync & async endpoints
├── database.py        # SQLAlchemy models + CRUD helpers        [BONUS]
├── celery_worker.py   # Celery background task                  [BONUS]
├── requirements.txt   # Python dependencies
├── .env.example       # Environment variable template
├── .gitignore
└── data/
    └── sample.pdf     # Place your financial PDF here
```

---

## License

MIT
