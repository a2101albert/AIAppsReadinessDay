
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

Note, if powershell fails to run (vscode with git bash for example), just run post-provision scripts that generate the .env manually ./scripts/generate-env.sh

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

Open: http://localhost:8000/docs

```bash
cd web
python -m http.server 5173
```

Open: http://localhost:5173
Make sure the "Backend URL" in the footer points to http://localhost:8000


## Environment Variables

After running `azd up`, a `.env` file is automatically generated with these variables:

| Variable | Description |
|----------|-------------|
| `AZURE_AI_PROJECT_ENDPOINT` | Azure AI Foundry project endpoint |
| `AZURE_AI_MODEL_DEPLOYMENT_NAME` | Deployed model name (e.g., gpt-5-mini) |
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

## Evaluations (Azure AI Foundry)
Use datasets in `data/evals/*.jsonl`. The baseline behavior is **intentionally weak** (small chunks, no rerank, lenient filters) so many tests will **fail**, guiding participants to:
1. Increase `CHUNK_SIZE` and `TOP_K`, enable semantic re-ranking, add synonym maps.
2. Strengthen prompts to **force citations** (and verify coverage).
3. Turn filters from **warn** to **block**; add PII checks.
4. Fix the timeline sorting bug.

## Azure AI Search – Index Schema
See `infra/search_index.json` for a suggested schema. Use an ingestion script/notebook to push Markdown KB content. You can also run locally without Search (fallback retrieval).

## Workshop Flow
See `workshop.md` for a 2–3h guided exercise.

## License
MIT (for workshop/demo use)
