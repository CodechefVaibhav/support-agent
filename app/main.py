"""HTTP entry point (lifecycle step 0: ingress).

Run with:  uvicorn app.main:app --reload
"""

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from app.agent.loop import SupportAgent
from app.config import Settings, get_settings
from app.llm.base import LLMClient
from app.telemetry import setup_tracing, shutdown_tracing
from app.tools.support_tools import build_registry


def build_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "fake":
        from app.llm.fake import RuleBasedLLM

        return RuleBasedLLM()
    from app.llm.anthropic_llm import AnthropicLLM

    return AnthropicLLM(settings)


def build_agent(settings: Settings) -> SupportAgent:
    return SupportAgent(
        llm=build_llm(settings),
        tools=build_registry(),
        max_iterations=settings.max_agent_iterations,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_tracing(settings)
    app.state.agent = build_agent(settings)
    yield
    shutdown_tracing()


app = FastAPI(title="Support Agent", version="0.1.0", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None
    # Phase 1 trusts the caller. Phase 2 takes the user from an authenticated token.
    user_id: str = "anonymous"


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    trace_id: str
    iterations: int
    stop_reason: str
    tools_used: list[str]
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request) -> ChatResponse:
    # A sync endpoint: FastAPI runs it in a worker thread, so the blocking model call
    # does not stall the event loop.
    session_id = body.session_id or str(uuid.uuid4())
    agent: SupportAgent = request.app.state.agent
    result = agent.run(body.message, session_id=session_id, user_id=body.user_id)
    return ChatResponse(
        answer=result.answer,
        session_id=session_id,
        trace_id=result.trace_id,
        iterations=result.iterations,
        stop_reason=result.stop_reason,
        tools_used=result.tools_used,
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        cache_read_input_tokens=result.usage.cache_read_input_tokens,
    )
