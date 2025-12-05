
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any
import os

from .config import settings
from .tracing import tracer
from .rag import retrieve, build_timeline
from .filters import apply_custom_filters

app = FastAPI(title="Microsoft Museum Curator (Agentless)")

class AskRequest(BaseModel):
    question: str

class AskResponse(BaseModel):
    answer: str
    citations: List[Dict[str, Any]]
    trace_id: str

class TimelineRequest(BaseModel):
    topic: str

from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any
import os

from .config import settings
from .tracing import tracer
from .rag import retrieve, build_timeline
from .filters import apply_custom_filters

import httpx

app = FastAPI(title="Microsoft Museum Curator (Agentless)")


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    citations: List[Dict[str, Any]]
    trace_id: str


class TimelineRequest(BaseModel):
    topic: str


class TimelineResponse(BaseModel):
    timeline: List[Dict[str, Any]]
    trace_id: str


class EvalHookRequest(BaseModel):
    input: str
    mode: str | None = "ask"  # ask | timeline | quiz (quiz omitted for brevity)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    with tracer.start_as_current_span("ask_pipeline") as span:
        evidences = retrieve(req.question)
        # intentionally weak citation enforcement in baseline
        citations = [{"title": e["title"], "source_url": e["source_url"]} for e in evidences if e.get("source_url")]
        # Compose answer
        answer = await compose_answer(req.question, evidences)
        decision = apply_custom_filters(answer, citations)
        span.set_attribute("filters_triggered", ",".join(decision.rules_triggered))
        span.set_attribute("decision", decision.reason)
        return AskResponse(answer=answer, citations=citations, trace_id=span.get_span_context().trace_id.to_bytes(16, 'big').hex())


async def compose_answer(question: str, evidences: List[Dict[str, Any]]) -> str:
    # If Foundry / OpenAI-compatible endpoint configured, call it via httpx; else local template.
    if settings.FOUNDRY_AGENT_ENDPOINT and settings.FOUNDRY_AGENT_API_KEY:
        try:
            system = open("app/prompts/answer_system.md", "r", encoding="utf-8").read()
            content = "\n\n".join([e.get("content", "") for e in evidences])
            payload = {
                "model": settings.FOUNDRY_AGENT_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Question: {question}\nEvidence:\n{content}"}
                ],
                "temperature": 0.2,
            }
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.FOUNDRY_AGENT_API_KEY}",
            }
            url = settings.FOUNDRY_AGENT_ENDPOINT.rstrip("/") + "/v1/chat/completions"
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, headers=headers, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            # OpenAI-compatible response: data['choices'][0]['message']['content']
            return data.get("choices", [])[0].get("message", {}).get("content", "")
        except Exception:
            # fall through to local template on any error
            pass
    # Local template: weak and likely to miss citations
    chunks = [e.get("content", "").strip()[:200] for e in evidences]
    ans = f"Based on available evidence, here is a concise answer about: {question}.\n" + "\n".join(chunks)
    ans += "\n\nCitations:\n" + "\n".join([f"- {e.get('source_url','')}" for e in evidences])
    return ans


@app.post("/timeline", response_model=TimelineResponse)
async def timeline(req: TimelineRequest):
    with tracer.start_as_current_span("timeline_pipeline") as span:
        tl = build_timeline(req.topic)
        return TimelineResponse(timeline=tl, trace_id=span.get_span_context().trace_id.to_bytes(16, 'big').hex())


@app.post("/eval-hook")
async def eval_hook(req: EvalHookRequest):
    if req.mode == "timeline":
        tl = build_timeline(req.input)
        return {"timeline": tl}
    # default ask
    evidences = retrieve(req.input)
    answer = await compose_answer(req.input, evidences)
    citations = [{"title": e["title"], "source_url": e["source_url"]} for e in evidences if e.get("source_url")]
    decision = apply_custom_filters(answer, citations)
    return {"answer": answer, "citations": citations, "safetyDecision": decision.reason}
