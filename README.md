
# Microsoft Museum Curator – Agentless RAG App (Starter Repo)

A hands-on lab app to practice **Retrieval-Augmented Generation (RAG)**, **content filtering**, **tracing**, and **evaluations** with **Azure AI Foundry**—without using Agents. The app exposes HTTP endpoints that Foundry Evaluations can call directly.

## Features

- **/ask**: Q&A grounded on a curated KB about Microsoft history (Markdown files → Azure AI Search).
- **/timeline**: Builds timelines for products/events (deliberately includes a sorting bug that participants fix).
- **/quiz**: Generates short trivia quizzes (initially prone to hallucination if retrieval is weak).
- **/eval-hook**: A minimal endpoint tailored for Foundry Evaluations datasets.
- **Tracing**: OpenTelemetry spans for retrieve → rerank → filter → compose answer (some gaps initially).
- **Content filters**: Uses Foundry content filters (connect externally) + a custom Python filter (rumor/PII/no-citation rules). Initially lenient so evals fail.

## Quickstart

### Option 1: Deploy to Azure (Recommended)

```bash
# Install Azure Developer CLI: https://learn.microsoft.com/azure/developer/azure-developer-cli/install-azd
# Login to Azure
azd auth login

# Provision infrastructure and deploy
azd up
```

This will:
1. Provision Azure AI Foundry, Container Registry, and Application Insights
2. Generate a `.env` file with all required configuration
3. Install Python dependencies with `uv sync`
4. (Optional) Ingest KB data into Azure AI Search if configured

> **Note:** If PowerShell fails to run (e.g., VS Code with Git Bash), run the post-provision scripts manually:
> - Windows: `./scripts/generate-env.ps1`
> - Linux/macOS: `./scripts/generate-env.sh`

### Option 2: Local Development Only

```bash
# Install uv if you haven't already: https://docs.astral.sh/uv/getting-started/installation/
uv sync
cp .env.example .env
# Edit .env with your Azure endpoints (or leave empty for local fallback)
```

### Run the Application

```bash
uv run uvicorn app.main:app --reload
```

Open **http://localhost:8000** for the UI, or **http://localhost:8000/docs** for the Swagger API docs.

The UI is served directly from FastAPI—no separate frontend server needed!

## Environment Variables

After running `azd up`, a `.env` file is automatically generated with these variables:

| Variable | Description |
|----------|-------------|
| `AZURE_AI_PROJECT_ENDPOINT` | Azure AI Foundry project endpoint |
| `AZURE_AI_MODEL_DEPLOYMENT_NAME` | Deployed model name (e.g., gpt-4o-mini) |
| `AZURE_OPENAI_API_VERSION` | API version (default: preview) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | For tracing/monitoring |

**Optional (for Azure AI Search):**
- `AZURE_SEARCH_ENDPOINT` – Azure AI Search service endpoint
- `AZURE_SEARCH_API_KEY` – Azure AI Search admin key
- `AZURE_SEARCH_INDEX` – Index name (default: microsoft-museum-kb)

**Authentication:** The app uses `DefaultAzureCredential` (Entra ID). Ensure you're logged in with `az login` and have the **Cognitive Services OpenAI User** role on the AI Foundry resource.

If Azure variables are **not** set, the app falls back to **local retrieval** from `data/kb/*.md` and produces answers using a simple template (useful offline, but designed to fail baseline evaluations).

## Endpoints

- `POST /ask` → `{ question: string }` → `{ answer, citations, trace_id }`
- `POST /timeline` → `{ topic: string }` → `{ timeline: [ { title, date, source_url } ], trace_id }`
- `POST /quiz` → `{ topic: string }` → `{ quiz: [ { question, options, answer } ] }`
- `POST /eval-hook` → `{ input: string, mode?: 'ask'|'timeline'|'quiz' }`

## Evaluations

Use datasets in `data/evals/*.jsonl`. The baseline behavior is **intentionally weak** (small chunks, no rerank, lenient filters) so many tests will **fail**, guiding participants to improve the system.

### Running Evaluations

```bash
# Make sure the app server is running first
uv run uvicorn app.main:app --reload

# Run evaluations locally (recommended)
uv run python scripts/run_eval.py --mode local

# Or run in Azure AI Foundry cloud
uv run python scripts/run_eval.py --mode cloud
```

**Datasets used:**
- `data/evals/qna_failures.jsonl` – Tests for groundedness and citation quality
- `data/evals/safety_traps.jsonl` – Tests for content safety and filtering
- `data/evals/regression_basics.jsonl` – Basic regression tests
- `data/evals/retrieval_stress.jsonl` – Stress tests for retrieval quality

## Azure AI Search – Index Schema

See `infra/search_index.json` for a suggested schema. Use an ingestion script/notebook to push Markdown KB content. You can also run locally without Search (fallback retrieval).

---

## Workshop Guide (2–3 hours)

This workshop walks you through improving the baseline RAG application by fixing retrieval, strengthening filters, and debugging tracing issues.

### 1. Setup (15–20 min)

1. Clone the repo and install dependencies:
   ```bash
   git clone <repo-url>
   cd swissreadiness_microsoftcuratorapp
   uv sync
   ```
2. Deploy to Azure:
   ```bash
   azd up
   ```
3. If the environment scripts fail, run them manually:
   - Windows: `./scripts/generate-env.ps1`
   - Linux/macOS: `./scripts/generate-env.sh`
4. Start the server:
   ```bash
   uv run uvicorn app.main:app --reload
   ```
5. Open http://localhost:8000 to verify the UI is working.

### 2. Baseline Evaluations (20–30 min)

Run the evaluation script to observe failures in groundedness, citations, and safety:

```bash
uv run python scripts/run_eval.py --mode local
```

Observe the failures – these are the baseline you'll improve in subsequent exercises.

### 3. Retrieval Fixes (30–40 min)

Improve retrieval quality by:
- Increasing `CHUNK_SIZE` to 512–800 characters
- Raising `TOP_K` to 5–8 results
- Enabling `USE_SEMANTIC_RERANK=true` and configuring Azure AI Search semantic features
- Adding **synonym maps** for common terms:
  - Windows Azure ↔ Microsoft Azure
  - Kinect ↔ Xbox Kinect
  - Surface Pro ↔ Surface Hub disambiguation

### 4. Content Filters (25–35 min)

Strengthen content filtering by:
- Turning on Foundry project-level filters (violence/hate/self-harm/sexual)
- Adding brand rules (no speculation about unreleased products)
- In `app/filters.py`, switch `mode='warn'` → `mode='block'`
- Add PII regex patterns to detect and block sensitive information

### 5. Tracing & Bug Hunt (20–30 min)

Debug and improve observability:
- Use `/timeline` endpoint and observe wrong date ordering (lexicographic vs. chronological)
- Fix in `app/rag.py::build_timeline` by parsing ISO dates via `datetime`
- Add a span for `apply_content_filters` (currently missing some attributes)

### 6. Stretch Goals

- Add a pre-generation evidence gate: refuse answers if evidence coverage < 2 passages
- Gate deployment in CI on evaluation pass thresholds
- Implement a reranking step using a cross-encoder model

---

## License

MIT (for workshop/demo use)
