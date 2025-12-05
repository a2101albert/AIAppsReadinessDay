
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

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your Azure endpoints/keys
uvicorn app.main:app --reload
```

Open: http://localhost:8000/docs

```bash
cd web
python -m http.server 5173
```

Open: http://localhost:5173
Make sure the "Backend URL" in the footer points to http://localhost:8000


## Environment Variables
See `.env.example`. Required for cloud-powered runs:
- **FOUNDRY_AGENT_ENDPOINT**, **FOUNDRY_AGENT_API_KEY**, **FOUNDRY_AGENT_MODEL**
- **AZURE_SEARCH_ENDPOINT**, **AZURE_SEARCH_API_KEY**, **AZURE_SEARCH_INDEX**

If these are **not** set, the app falls back to **local retrieval** from `data/kb/*.md` and produces answers using a simple template (useful offline, but designed to fail baseline evaluations).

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
