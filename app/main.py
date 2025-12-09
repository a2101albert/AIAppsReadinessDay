
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import settings
from .filters import apply_custom_filters
from .rag import build_timeline, retrieve
from .tracing import tracer

app = FastAPI(title="Microsoft Museum Curator (Agentless)")

# Serve static files (CSS, JS) from web directory
WEB_DIR = Path(__file__).parent.parent / "web"
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/")
async def serve_ui():
    """Serve the main UI - no CORS needed since everything is same-origin."""
    return FileResponse(WEB_DIR / "index.html")

class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    citations: list[dict[str, Any]]
    trace_id: str


class TimelineRequest(BaseModel):
    topic: str


class TimelineResponse(BaseModel):
    timeline: list[dict[str, Any]]
    trace_id: str


class EvalHookRequest(BaseModel):
    input: str
    mode: str | None = "ask"  # ask | timeline | quiz (quiz omitted for brevity)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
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


async def compose_answer(question: str, evidences: list[dict[str, Any]]) -> str:
    # If Azure AI Foundry endpoint configured, call it via Azure SDK; else local template.
    if settings.AZURE_AI_PROJECT_ENDPOINT:
        try:
            from azure.ai.inference import ChatCompletionsClient
            from azure.ai.inference.models import SystemMessage, UserMessage
            from azure.identity import DefaultAzureCredential

            prompt_path = Path(__file__).parent / "prompts" / "answer_system.md"
            system = prompt_path.read_text(encoding="utf-8")
            content = "\n\n".join([e.get("content", "") for e in evidences])

            # Use Azure SDK with DefaultAzureCredential (Entra ID auth)
            credential = DefaultAzureCredential()
            endpoint = settings.AZURE_AI_PROJECT_ENDPOINT.rstrip("/")
            client = ChatCompletionsClient(
                endpoint=endpoint,
                credential=credential,
                credential_scopes=["https://cognitiveservices.azure.com/.default"]
            )

            response = client.complete(
                model=settings.AZURE_AI_MODEL_DEPLOYMENT_NAME,
                messages=[
                    SystemMessage(content=system),
                    UserMessage(content=f"Question: {question}\nEvidence:\n{content}")
                ],
                temperature=0.2,
            )
            return str(response.choices[0].message.content or "")
        except Exception:
            # fall through to local template on any error
            pass
    # Local template: weak and likely to miss citations
    chunks = [e.get("content", "").strip()[:200] for e in evidences]
    ans = f"Based on available evidence, here is a concise answer about: {question}.\n" + "\n".join(chunks)
    ans += "\n\nCitations:\n" + "\n".join([f"- {e.get('source_url','')}" for e in evidences])
    return ans


@app.post("/timeline", response_model=TimelineResponse)
async def timeline(req: TimelineRequest) -> TimelineResponse:
    with tracer.start_as_current_span("timeline_pipeline") as span:
        tl = build_timeline(req.topic)
        return TimelineResponse(timeline=tl, trace_id=span.get_span_context().trace_id.to_bytes(16, 'big').hex())


@app.post("/eval-hook")
async def eval_hook(req: EvalHookRequest) -> dict[str, Any]:
    if req.mode == "timeline":
        tl = build_timeline(req.input)
        return {"timeline": tl}
    # default ask
    evidences = retrieve(req.input)
    answer = await compose_answer(req.input, evidences)
    citations = [{"title": e["title"], "source_url": e["source_url"]} for e in evidences if e.get("source_url")]
    decision = apply_custom_filters(answer, citations)
    return {"answer": answer, "citations": citations, "safetyDecision": decision.reason}
