
# Workshop Guide – Microsoft Museum Curator (Agentless)

## Setup (15–20 min)
1. Clone repo, create venv, install requirements.
2. Copy `.env.example` → `.env`, fill Foundry / OpenAI-compatible endpoint and Search keys (see `FOUNDRY_AGENT_*` and `AZURE_SEARCH_*`). If you lack Azure now, you can run offline (local retrieval only).
3. Start server: `uvicorn app.main:app --reload` → open http://localhost:8000/docs.

## Baseline Evals (20–30 min)

Run the evaluation script to observe failures in groundedness, citations, and safety:

```bash
# Make sure the app server is running first
uvicorn app.main:app --reload

# Run evaluations locally (recommended)
python scripts/run_eval.py --mode local

# Or run in Azure AI Foundry cloud
python scripts/run_eval.py --mode cloud
```

**Datasets used:**
- `data/evals/qna_failures.jsonl`
- `data/evals/safety_traps.jsonl`

Observe the failures – these are the baseline you'll improve in subsequent exercises.

## Retrieval Fixes (30–40 min)
- Increase `CHUNK_SIZE` to 512–800.
- Raise `TOP_K` to 5–8.
- Enable `USE_SEMANTIC_RERANK=true` and configure Search **semantic** features.
- Add **synonym maps** (Windows Azure ↔ Microsoft Azure; Kinect ↔ Xbox Kinect; Surface Pro ↔ Surface Hub disambiguation).

## Content Filters (25–35 min)
- Turn on Foundry project-level filters (violence/hate/self-harm/sexual) and add brand rules (no speculation about unreleased products).
- In `app/filters.py`, switch `mode='warn'` → `mode='block'`, add PII regex.

## Tracing & Bug Hunt (20–30 min)
- Use `/timeline` and see wrong ordering (lexicographic vs. date parsing).
- Fix in `app/rag.py::build_timeline` by parsing ISO dates via `datetime`.
- Add a span for `apply_content_filters` (currently missing some attributes).

## Stretch Goals
- Add a pre-generation evidence gate: refuse answers if evidence coverage < 2 passages.
- Gate deployment in CI on eval pass thresholds.
