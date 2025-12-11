from __future__ import annotations

import logging
import re
import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openai import AzureOpenAI

import semantic_kernel as sk
from semantic_kernel.connectors.ai.open_ai import AzureTextEmbedding

from opentelemetry import trace

from .config import settings
from .tracing import tracer

# Logger for custom events - these will appear in Application Insights as traces/customEvents
logger = logging.getLogger(__name__)

# Lazy-initialized Semantic Kernel embedding service
_sk_embedding_service = None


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


def _get_sk_embedding_service():
    """Initialize and cache the Semantic Kernel embedding generator."""
    global _sk_embedding_service
    if _sk_embedding_service is not None:
        return _sk_embedding_service
    if not settings.AZURE_AI_ENDPOINT or not settings.AZURE_EMBEDDING_DEPLOYMENT_NAME:
        raise RuntimeError("Embedding configuration is missing")

    kernel = sk.Kernel()
    kernel.add_text_embedding_generation_service(
        "azure-embedding",
        AzureTextEmbedding(
            deployment_name=settings.AZURE_EMBEDDING_DEPLOYMENT_NAME,
            endpoint=settings.AZURE_AI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
        ),
    )
    _sk_embedding_service = kernel.get_text_embedding_generation_service("azure-embedding")
    return _sk_embedding_service



async def _embed_text(text: str) -> list[float]:
    """Generate embeddings for text using Semantic Kernel (async)."""
    if not settings.AZURE_AI_ENDPOINT or not settings.AZURE_EMBEDDING_DEPLOYMENT_NAME:
        raise RuntimeError("Embedding configuration is missing")
    try:
        service = _get_sk_embedding_service()
        vectors = await service.generate_embeddings_async([text])
        if not vectors:
            raise RuntimeError("No embedding returned from Semantic Kernel")
        first = vectors[0]
        # Embedding objects expose .vector; fall back to direct list if needed.
        return getattr(first, "vector", first)
    except Exception as sk_err:  # pragma: no cover - fallback path
        logger.warning("Semantic Kernel embedding failed;", extra={
            "custom_dimensions": {
                "event_type": "sk_embedding_failure",
                "error": str(sk_err),
            }
        })
        raise



async def retrieve(question: str, top_k: int | None = None) -> list[dict[str, Any]]:
    """Retrieve passages from Azure AI Search if configured, else local KB.
    Supports hybrid search (keyword + vector) when vectorizer is configured.
    Returns list of dict {content, source_url, title, score}
    """
    top_k = top_k or settings.TOP_K
    with tracer.start_as_current_span("retrieve_documents") as span:
        span.set_attribute("question", question)
        span.set_attribute("top_k", top_k)
        span.set_attribute("chunk_size", settings.CHUNK_SIZE)
        results: list[dict[str, Any]] = []
        
        # Get current trace context for correlation
        current_span = trace.get_current_span()
        trace_id = format(current_span.get_span_context().trace_id, '032x')
        
        if settings.AZURE_SEARCH_ENDPOINT and settings.AZURE_SEARCH_API_KEY:
            span.set_attribute("search_backend", "azure_ai_search")
            span.set_attribute("search_endpoint", settings.AZURE_SEARCH_ENDPOINT)
            span.set_attribute("search_index", settings.AZURE_SEARCH_INDEX)
            
            try:
                from azure.core.credentials import AzureKeyCredential
                from azure.search.documents import SearchClient
                from azure.search.documents.models import VectorQuery

                client = SearchClient(settings.AZURE_SEARCH_ENDPOINT, settings.AZURE_SEARCH_INDEX, AzureKeyCredential(settings.AZURE_SEARCH_API_KEY))
                
                # Try hybrid search (keyword + vector) using client-side embeddings
                try:
                    embedding = await _embed_text(question)
                    vector_query = VectorQuery(
                        vector=embedding,
                        k_nearest_neighbors=top_k,
                        fields="content_vector",
                        kind="vector"
                    )
                    search_results = client.search(
                        search_text=question,
                        vector_queries=[vector_query],
                        query_type="simple",
                        top=top_k
                    )
                    span.set_attribute("search_type", "hybrid")
                    logger.info("Search executed", extra={
                        "custom_dimensions": {
                            "event_type": "search_executed",
                            "search_type": "hybrid",
                            "query": question,
                            "trace_id": trace_id
                        }
                    })                    
                except Exception as vector_err:
                    search_results = client.search(question, query_type="simple", top=top_k)
                    span.set_attribute("search_type", "keyword")
                    logger.warning("Vector search fallback to keyword", extra={
                        "custom_dimensions": {
                            "event_type": "vector_search_fallback",
                            "reason": str(vector_err),
                            "query": question,
                            "trace_id": trace_id
                        }
                    })
                
                for doc in search_results:                    
                    score = doc.get("@search.score", 0.0)
                    results.append({
                        "content": doc.get("content", ""),
                        "source_url": doc.get("source_url", ""),
                        "title": doc.get("title", ""),
                        "score": score
                    })
                
                # Log search results - these appear as traces in the transaction
                if results:
                    logger.info("Documents found", extra={
                        "custom_dimensions": {
                            "event_type": "documents_found",
                            "count": len(results),
                            "titles": ", ".join([r["title"] for r in results[:5]]),
                            "top_score": results[0]["score"] if results else 0.0,
                            "query": question,
                            "trace_id": trace_id
                        }
                    })
                else:
                    logger.warning("No documents found", extra={
                        "custom_dimensions": {
                            "event_type": "no_documents_found",
                            "query": question,
                            "trace_id": trace_id
                        }
                    })
                    
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("search_error", str(e))
                logger.error("Search failed", extra={
                    "custom_dimensions": {
                        "event_type": "search_failed",
                        "error": str(e),
                        "error_type": type(e).__name__,
                        "query": question,
                        "trace_id": trace_id
                    }
                })
        else:
            span.set_attribute("search_backend", "local_kb")
            logger.info("Using local KB fallback", extra={
                "custom_dimensions": {
                    "event_type": "using_local_fallback",
                    "reason": "Azure Search not configured",
                    "trace_id": trace_id
                }
            })
            
            for p in LOCAL_KB:
                score = sum(1 for w in question.lower().split() if w in p.content.lower())
                results.append({
                    "content": p.content,
                    "source_url": p.source_url,
                    "title": p.title,
                    "score": float(score)
                })
            
        results = sorted(results, key=lambda r: r.get("score", 0.0), reverse=True)[:top_k]
        
        # Final result summary
        span.set_attribute("documents_retrieved", len(results))
        span.set_attribute("has_results", len(results) > 0)
        if results:
            span.set_attribute("result_titles", ", ".join([r["title"] for r in results]))
            span.set_attribute("top_score", results[0]["score"])
        
        return results


async def build_timeline(topic: str) -> list[dict[str, Any]]:
    """Deliberately buggy sort: lexicographic on date string instead of parsed date."""
    with tracer.start_as_current_span("build_timeline") as span:
        evidences = await retrieve(topic, top_k=5)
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
