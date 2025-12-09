
import os
import glob
from typing import List, Dict, Any
from dataclasses import dataclass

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

def _load_local_kb() -> List[Passage]:
    items: List[Passage] = []
    for path in glob.glob(os.path.join(os.path.dirname(__file__), '..', 'data', 'kb', '*.md')):
        title = os.path.basename(path).replace('.md', '')
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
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


def retrieve(question: str, top_k: int = None) -> List[Dict[str, Any]]:
    """Retrieve passages from Azure AI Search if configured, else local KB.
    Returns list of dict {content, source_url, title, score}
    """
    top_k = top_k or settings.TOP_K
    with tracer.start_as_current_span("retrieve_documents") as span:
        span.set_attribute("top_k", top_k)
        span.set_attribute("chunk_size", settings.CHUNK_SIZE)
        results: List[Dict[str, Any]] = []
        if settings.AZURE_SEARCH_ENDPOINT and settings.AZURE_SEARCH_API_KEY:
            try:
                from azure.search.documents import SearchClient
                from azure.core.credentials import AzureKeyCredential
                client = SearchClient(settings.AZURE_SEARCH_ENDPOINT, settings.AZURE_SEARCH_INDEX_NAME, AzureKeyCredential(settings.AZURE_SEARCH_API_KEY))
                search_results = client.search(question, query_type="simple")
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


def build_timeline(topic: str) -> List[Dict[str, Any]]:
    """Deliberately buggy sort: lexicographic on date string instead of parsed date."""
    with tracer.start_as_current_span("build_timeline") as span:
        evidences = retrieve(topic, top_k=5)
        timeline = []
        for ev in evidences:
            # naive date extraction (not robust)
            import re
            m = re.search(r"(19|20)\d{2}(-\d{2}-\d{2})?", ev["content"])  # picks first year/date
            date = m.group(0) if m else ""
            timeline.append({"title": ev["title"], "date": date, "source_url": ev["source_url"]})
        # BUG: wrong sort (lexicographic string sort)
        timeline.sort(key=lambda x: x["date"])  # Participants will fix to parse via datetime
        span.set_attribute("entries", len(timeline))
        return timeline
