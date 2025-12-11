
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, AzureChatPromptExecutionSettings
from semantic_kernel.contents import ChatHistory
from azure.identity  import DefaultAzureCredential

from .config import settings
from .filters import apply_custom_filters
from .rag import build_timeline, retrieve
from .tracing import tracer

app = FastAPI(title="Microsoft Museum Curator (Agentless)")

# Initialize Semantic Kernel with Azure OpenAI if configured
kernel: Kernel | None = None
chat_service: AzureChatCompletion | None = None
if settings.AZURE_AI_ENDPOINT:
    try:
        from azure.identity import DefaultAzureCredential
        
        credential = DefaultAzureCredential()
        deployment_name = settings.AZURE_AI_MODEL_DEPLOYMENT_NAME or "gpt-4o-mini"
    
        kernel = Kernel()
        chat_service = AzureChatCompletion(
            deployment_name=deployment_name,
            endpoint=settings.AZURE_AI_ENDPOINT,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            service_id="azure-chat",
            credential=credential,
        )
        kernel.add_service(chat_service)
        print(f"✅ Semantic Kernel initialized with endpoint: {settings.AZURE_AI_ENDPOINT} with deployment: {deployment_name}")
    except Exception as e:
        print(f"❌ Failed to initialize Semantic Kernel: {e}")
        kernel = None
        chat_service = None
else:
    print("⚠️ AZURE_AI_ENDPOINT not set, using local fallback")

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
        evidences = await retrieve(req.question)
        print(evidences)
        # intentionally weak citation enforcement in baseline
        citations = [{"title": e["title"], "source_url": e["source_url"]} for e in evidences]
        # Compose answer
        answer = await compose_answer(req.question, evidences)
        decision = apply_custom_filters(answer, citations)
        span.set_attribute("filters_triggered", ",".join(decision.rules_triggered))
        span.set_attribute("decision", decision.reason)
        return AskResponse(answer=answer, citations=citations, trace_id=span.get_span_context().trace_id.to_bytes(16, 'big').hex())


async def compose_answer(question: str, evidences: list[dict[str, Any]]) -> str:
    # If Semantic Kernel is configured, use it for better tracing
    if kernel is not None and chat_service is not None:
        try:
            prompt_path = Path(__file__).parent / "prompts" / "answer_system.md"
            system = prompt_path.read_text(encoding="utf-8")
            content = "\n\n".join([e.get("content", "") for e in evidences])

            chat_history = ChatHistory()
            chat_history.add_system_message(system)
            chat_history.add_user_message(f"Question: {question}\nEvidence:\n{content}")

            # Use Semantic Kernel's chat completion - automatically traced
            # Note: Reasoning models use tokens for internal reasoning, so we need
            # a higher limit to leave room for the actual response output
            execution_settings = AzureChatPromptExecutionSettings(
                max_completion_tokens=4000                
            )
            response = await chat_service.get_chat_message_contents(
                chat_history=chat_history,
                settings=execution_settings,
            )
            print (response)
            print(response[0].content)
            if response and len(response) > 0:
                return str(response[0].content or "")
            return ""
        except Exception as e:
            # fall through to local template on any error
            print(f"❌ LLM call failed: {e}")
            pass
    # Local template: weak and likely to miss citations
    # Clean up wiki markup from content
    def clean_wiki_markup(text: str) -> str:
        import re
        # Remove {{...}} templates
        text = re.sub(r'\{\{[^}]+\}\}', '', text)
        # Remove {.wikilink} and similar class attributes
        text = re.sub(r'\{[^}]*\}', '', text)
        # Convert [[wiki links]] to plain text
        text = re.sub(r'\[\[([^\]|]+)\|?[^\]]*\]\]', r'\1', text)
        # Fix malformed markdown links: ([text](url)) -> [text](url)
        text = re.sub(r'\(\[([^\]]+)\]\(([^)]+)\)\)', r'[\1](\2)', text)
        # Fix inline citations with leading parenthesis: ([text](url) -> [text](url)
        text = re.sub(r'\(\[([^\]]+)\]\(([^)]+)\)(?!\))', r'[\1](\2)', text)
        # Clean up extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    chunks = [clean_wiki_markup(e.get("content", "").strip()[:200]) for e in evidences]
    ans = f"Based on available evidence, here is a concise answer about: {question}.\n\n" + "\n\n".join(chunks)
    ans += "\n\n## Citations\n" + "\n".join([f"- {e.get('source_url','')}" for e in evidences])
    return ans


@app.post("/timeline", response_model=TimelineResponse)
async def timeline(req: TimelineRequest) -> TimelineResponse:
    with tracer.start_as_current_span("timeline_pipeline") as span:
        tl = await build_timeline(req.topic)
        return TimelineResponse(timeline=tl, trace_id=span.get_span_context().trace_id.to_bytes(16, 'big').hex())


@app.post("/eval-hook")
async def eval_hook(req: EvalHookRequest) -> dict[str, Any]:
    if req.mode == "timeline":
        tl = await build_timeline(req.input)
        return {"timeline": tl}
    # default ask
    evidences = await retrieve(req.input)
    answer = await compose_answer(req.input, evidences)
    citations = [{"title": e["title"], "source_url": e["source_url"]} for e in evidences if e.get("source_url")]
    decision = apply_custom_filters(answer, citations)
    return {"answer": answer, "citations": citations, "safetyDecision": decision.reason}
