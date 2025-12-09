from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import settings
from .tracing import tracer


@dataclass
class Passage:
    id: str
    title: str
    product: str
    date: str
    year: int
    content: str
    source_url: str

# === Local fallback retriever over Markdown files ===


def _load_local_kb() -> list[Passage]:
    items: list[Passage] = []
    kb_path = Path(__file__).parent.parent / "data" / "kb"
    for path in kb_path.glob("*.md"):
        title = path.stem
        text = path.read_text(encoding="utf-8")
        # naive chunking (intentionally small to trigger failures)
        chunks = [text[i:i+settings.CHUNK_SIZE] for i in range(0, len(text), settings.CHUNK_SIZE)]
        for idx, ch in enumerate(chunks):
            items.append(Passage(
                id=f"{title}-{idx}",
                title=title,
                product=title,
                date="",
                year=0,
                content=ch,
                source_url=f"local://{title}"
            ))
    return items

LOCAL_KB = _load_local_kb()


def retrieve(question: str, top_k: int | None = None) -> list[dict[str, Any]]:
    """Retrieve passages from Azure AI Search if configured, else local KB.
    Supports hybrid search (keyword + vector) when vectorizer is configured.
    Returns list of dict {content, source_url, title, score}
    """
    top_k = top_k or settings.TOP_K
    with tracer.start_as_current_span("retrieve_documents") as span:
        span.set_attribute("top_k", top_k)
        span.set_attribute("chunk_size", settings.CHUNK_SIZE)
        results: list[dict[str, Any]] = []
        if settings.AZURE_SEARCH_ENDPOINT and settings.AZURE_SEARCH_API_KEY:
            try:
                from azure.core.credentials import AzureKeyCredential
                from azure.search.documents import SearchClient
                from azure.search.documents.models import VectorizableTextQuery

                client = SearchClient(settings.AZURE_SEARCH_ENDPOINT, settings.AZURE_SEARCH_INDEX, AzureKeyCredential(settings.AZURE_SEARCH_API_KEY))
                
                # Try hybrid search (keyword + vector) using integrated vectorization
                # The vectorizer configured in the index will convert the text query to a vector
                try:
                    vector_query = VectorizableTextQuery(
                        text=question,
                        k_nearest_neighbors=top_k,
                        fields="content_vector",
                        weight=0.5  # Balance keyword and vector results
                    )
                    search_results = client.search(
                        search_text=question,
                        vector_queries=[vector_query],
                        query_type="simple",
                        top=top_k
                    )
                    span.set_attribute("search_type", "hybrid")
                except Exception:
                    # Fallback to keyword-only search if vector search fails
                    # (e.g., vectorizer not configured or index doesn't have vector field)
                    search_results = client.search(question, query_type="simple", top=top_k)
                    span.set_attribute("search_type", "keyword")
                
                for doc in search_results:
                    results.append({
                        "content": doc.get("content", ""),
                        "source_url": doc.get("source_url", ""),
                        "title": doc.get("title", ""),
                        "score": doc.get("@search.score", 0.0)
                    })
            except Exception as e:
                span.record_exception(e)
        else:
            # naive local retrieval: rank by substring count (very weak)
            for p in LOCAL_KB:
                score = sum(1 for w in question.lower().split() if w in p.content.lower())
                results.append({
                    "content": p.content,
                    "source_url": p.source_url,
                    "title": p.title,
                    "score": float(score)
                })
        results = sorted(results, key=lambda r: r.get("score", 0.0), reverse=True)[:top_k]
        span.set_attribute("evidence_count", len(results))
        return results


def build_timeline(topic: str) -> list[dict[str, Any]]:
    """Deliberately buggy sort: lexicographic on date string instead of parsed date."""
    with tracer.start_as_current_span("build_timeline") as span:
        evidences = retrieve(topic, top_k=5)
        timeline: list[dict[str, Any]] = []
        for ev in evidences:
            # naive date extraction (not robust)
            m = re.search(r"(19|20)\d{2}(-\d{2}-\d{2})?", ev["content"])  # picks first year/date
            date = m.group(0) if m else ""
            timeline.append({"title": ev["title"], "date": date, "source_url": ev["source_url"]})
        # BUG: wrong sort (lexicographic string sort)
        timeline.sort(key=lambda x: x["date"])  # Participants will fix to parse via datetime
        span.set_attribute("entries", len(timeline))
        return timeline
