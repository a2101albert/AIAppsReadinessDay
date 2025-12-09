# Microsoft Museum Curator - AI Coding Agent Instructions

## Project Overview
This is an **Agentless RAG (Retrieval-Augmented Generation) application** designed as a hands-on workshop lab. It uses **FastAPI** for the backend, **Azure AI Search** for retrieval, and **Azure AI Foundry** for generation and evaluation. The frontend is a simple static site.

**Key Goal**: The codebase intentionally contains "weak" implementations (naive retrieval, lenient filters, bugs) to demonstrate RAG failures. Improvements are part of the workshop exercises.

## Architecture & Core Components

### Backend (`app/`)
- **Entry Point**: `app/main.py` defines FastAPI endpoints (`/ask`, `/timeline`, `/quiz`, `/eval-hook`).
- **RAG Logic**: `app/rag.py` handles:
  - `retrieve()`: Fetches documents from Azure AI Search (or local fallback).
  - `compose_answer()`: Generates answers using Azure AI Foundry (or local template).
  - `build_timeline()`: **Contains a deliberate sorting bug** for workshop participants to fix.
- **Configuration**: `app/config.py` loads settings from environment variables.
- **Tracing**: `app/tracing.py` sets up OpenTelemetry. Use `with tracer.start_as_current_span("name"):` for instrumentation.
- **Filters**: `app/filters.py` implements custom content filters (currently lenient).

### Infrastructure (`infra/`)
- **Bicep**: Defines Azure resources (AI Foundry, Container Registry, Monitoring).
- **Search Index**: `infra/search_index.json` defines the schema for Azure AI Search.

### Data (`data/`)
- **Knowledge Base**: Markdown files in `data/kb/` are the source of truth.
- **Evaluations**: JSONL files in `data/evals/` are used for Azure AI Foundry evaluations.

## Developer Workflows

### Local Development
1.  **Backend**:
    ```bash
    # Activate venv
    uvicorn app.main:app --reload
    ```
    Access Swagger UI at `http://localhost:8000/docs`.
2.  **Frontend**:
    ```bash
    cd web
    python -m http.server 5173
    ```
    Access UI at `http://localhost:5173`.

### Evaluations
- Evaluations are run via **Azure AI Foundry** targeting the `/eval-hook` endpoint.
- Datasets: `data/evals/*.jsonl`.

### Deployment
- Uses **Azure Developer CLI (`azd`)**:
    ```bash
    azd up
    ```

## Coding Conventions & Patterns

### RAG Pipeline
- **Retrieval**: `retrieve(question)` returns `List[Dict]` with keys: `content`, `source_url`, `title`, `score`.
- **Generation**: `compose_answer` uses `httpx` to call the Foundry endpoint.
- **Fallback**: If Azure env vars are missing, the app falls back to local file-based retrieval and template-based generation. **Preserve this fallback mechanism.**

### Tracing
- Instrument critical paths using the global `tracer`:
    ```python
    from .tracing import tracer
    
    with tracer.start_as_current_span("operation_name") as span:
        span.set_attribute("custom.attribute", value)
        # ... logic ...
    ```

### Environment Variables
- Access all config via `app.config.settings`. Do not use `os.getenv` directly in business logic.

### Workshop Specifics
- **Do not fix the "weak" baseline unless explicitly asked.** The low `CHUNK_SIZE`, missing reranking, and lenient filters are intentional.
- **Timeline Bug**: `app/rag.py` sorts dates lexicographically. This is a known issue for participants to fix.

## Common Tasks
- **Adding a new endpoint**: Add to `app/main.py`, define Pydantic models for request/response.
- **Modifying Retrieval**: Edit `app/rag.py`. Note the dual path (Azure Search vs. Local).
- **Updating Infrastructure**: Edit `infra/main.bicep` or module files in `infra/app/`.
