# Microsoft Museum Curator - AI Coding Agent Instructions

## Project Overview
This is an **Agentless RAG (Retrieval-Augmented Generation) application** designed as a hands-on workshop lab. It uses **FastAPI** for the backend, **Azure AI Search** for retrieval (with integrated vectorization), and **Azure AI Foundry** for generation and evaluation. The frontend is a simple static site.

**Key Goal**: The codebase intentionally contains "weak" implementations (naive retrieval, lenient filters, bugs) to demonstrate RAG failures. Improvements are part of the workshop exercises.

## Architecture & Core Components

### Backend (`app/`)
- **Entry Point**: `app/main.py` defines FastAPI endpoints (`/ask`, `/timeline`, `/quiz`, `/eval-hook`).
- **RAG Logic**: `app/rag.py` handles:
  - `retrieve()`: Fetches documents from Azure AI Search using hybrid search (keyword + vector) or local fallback.
  - `compose_answer()`: Generates answers using Azure AI Foundry (or local template).
  - `build_timeline()`: **Contains a deliberate sorting bug** for workshop participants to fix.
- **Configuration**: `app/config.py` loads settings from environment variables.
- **Tracing**: `app/tracing.py` sets up OpenTelemetry. Use `with tracer.start_as_current_span("name"):` for instrumentation.
- **Filters**: `app/filters.py` implements custom content filters (currently lenient).

### Infrastructure (`infra/`)
- **Bicep Modules**:
  - `infra/main.bicep`: Main deployment orchestrating all resources
  - `infra/app/ai-foundry.bicep`: AI Foundry account, project, and model deployments (GPT + embedding)
  - `infra/app/search.bicep`: Azure AI Search service with system-assigned managed identity
  - `infra/app/monitoring.bicep`: Log Analytics and Application Insights
  - `infra/app/container-registry.bicep`: Azure Container Registry
  - `infra/app/rbac/`: Role assignments for service-to-service authentication
- **Search Index**: `infra/search_index.json` defines the schema for Azure AI Search including vector field and integrated vectorizer.
- **Ingest Script**: `infra/ingest_search.py` uploads KB documents to Azure AI Search with vector support.

### Vector Search & Integrated Vectorization
The application uses **Azure AI Search integrated vectorization**:
- **Embedding Model**: `text-embedding-ada-002` deployed in AI Foundry
- **Vector Field**: `content_vector` (1536 dimensions) in the search index
- **Vectorizer**: Configured in the index to automatically convert text queries to vectors at query time
- **RBAC**: Search service's managed identity has `Cognitive Services OpenAI User` role on AI Foundry to call the embedding model
- **Hybrid Search**: `retrieve()` combines keyword search with vector similarity for better results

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

### Indexing Documents
After deployment, ingest documents into Azure AI Search:
```bash
python infra/ingest_search.py
```
Required env vars: `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY`, `AZURE_AI_ENDPOINT`, `AZURE_EMBEDDING_DEPLOYMENT_NAME`

## Coding Conventions & Patterns

### RAG Pipeline
- **Retrieval**: `retrieve(question)` returns `List[Dict]` with keys: `content`, `source_url`, `title`, `score`.
  - Uses `VectorizableTextQuery` for integrated vectorization (query-time embedding)
  - Falls back to keyword-only search if vector search fails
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
- Key variables for vector search:
  - `AZURE_SEARCH_ENDPOINT`: Azure AI Search endpoint
  - `AZURE_SEARCH_API_KEY`: Azure AI Search admin key
  - `AZURE_AI_ENDPOINT`: AI Foundry endpoint (for vectorizer)
  - `AZURE_EMBEDDING_DEPLOYMENT_NAME`: Embedding model deployment name

### Workshop Specifics
- **Do not fix the "weak" baseline unless explicitly asked.** The low `CHUNK_SIZE`, missing reranking, and lenient filters are intentional.
- **Timeline Bug**: `app/rag.py` sorts dates lexicographically. This is a known issue for participants to fix.

## Common Tasks
- **Adding a new endpoint**: Add to `app/main.py`, define Pydantic models for request/response.
- **Modifying Retrieval**: Edit `app/rag.py`. Note the dual path (Azure Search vs. Local) and hybrid search support.
- **Updating Infrastructure**: Edit `infra/main.bicep` or module files in `infra/app/`.
- **Updating Search Index Schema**: Edit `infra/search_index.json`, then recreate the index (delete and re-run ingest script).
