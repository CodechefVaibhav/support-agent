"""The agent loop, written by hand.

This is the heart of every agent and the thing frameworks hide from you:

    while not done:
        response = model(system, tools, conversation)     # reason
        if response wants tools:
            results = run each tool                        # act
            conversation += response + results             # observe
        else:
            done = True                                    # answer

Phase 5 rebuilds this as a LangGraph state machine. Reading this version first makes it
obvious what the graph is doing for you.

Every step is wrapped in an OpenTelemetry span, so one request becomes one trace:
    agent.request
      llm.call (iteration 1)
      tool.get_order
      tool.list_payments
      llm.call (iteration 2)
"""

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Span, Status, StatusCode

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.sessions import InMemorySessionStore
from app.llm.base import LLMClient, LLMResponse, ToolCall, Usage
from app.tools.registry import ToolError, ToolRegistry

logger = logging.getLogger(__name__)
tracer = trace.get_tracer("support_agent.agent")

REFUSAL_REPLY = "Sorry, I can't help with that request."
STEP_LIMIT_REPLY = (
    "Sorry, I couldn't finish working on this within my step limit. "
    "A member of the support team will follow up."
)


@dataclass
class AgentResult:
    answer: str
    stop_reason: str
    iterations: int
    tools_used: list[str] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    trace_id: str = ""


class SupportAgent:
    def __init__(
        self,
        llm: LLMClient,
        tools: ToolRegistry,
        sessions: InMemorySessionStore | None = None,
        max_iterations: int = 8,
    ) -> None:
        self._llm = llm
        self._tools = tools
        self._sessions = sessions or InMemorySessionStore()
        self._max_iterations = max_iterations

    def run(self, message: str, session_id: str, user_id: str = "anonymous") -> AgentResult:
        with tracer.start_as_current_span("agent.request") as root:
            # Trace-level attributes: Langfuse groups traces by session and user.
            root.set_attribute("langfuse.observation.type", "agent")
            root.set_attribute("langfuse.trace.name", "support-chat")
            root.set_attribute("langfuse.session.id", session_id)
            root.set_attribute("langfuse.user.id", user_id)
            root.set_attribute("langfuse.observation.input", message)

            result = self._loop(message, session_id)

            result.trace_id = format(root.get_span_context().trace_id, "032x")
            root.set_attribute("langfuse.observation.output", result.answer)
            root.set_attribute("agent.iterations", result.iterations)
            root.set_attribute("agent.stop_reason", result.stop_reason)
            return result

    def _loop(self, message: str, session_id: str) -> AgentResult:
        history = self._sessions.history(session_id)
        messages: list[dict[str, Any]] = [*history, {"role": "user", "content": message}]
        tool_specs = self._tools.specs()
        usage = Usage()
        tools_used: list[str] = []

        for iteration in range(1, self._max_iterations + 1):
            response = self._call_llm(messages, tool_specs, iteration)
            usage.add(response.usage)
            # Append the assistant turn exactly as returned (it may hold thinking blocks).
            messages.append({"role": "assistant", "content": response.assistant_content})

            if response.stop_reason == "tool_use" and response.tool_calls:
                # All results go back in ONE user message, matched by tool_use_id.
                results = [self._run_tool(call) for call in response.tool_calls]
                tools_used.extend(call.name for call in response.tool_calls)
                messages.append({"role": "user", "content": results})
                continue

            answer = REFUSAL_REPLY if response.stop_reason == "refusal" else response.text
            # Only complete turns are saved, so the next request starts from a clean history.
            self._sessions.save(session_id, messages)
            return AgentResult(answer, response.stop_reason, iteration, tools_used, usage)

        # Step limit hit: do not save the half-finished turn.
        logger.warning("agent hit max_iterations=%s for session %s", self._max_iterations, session_id)
        return AgentResult(STEP_LIMIT_REPLY, "max_iterations", self._max_iterations, tools_used, usage)

    def _call_llm(self, messages: list[dict[str, Any]], tool_specs: list[dict[str, Any]], iteration: int) -> LLMResponse:
        with tracer.start_as_current_span("llm.call") as span:
            span.set_attribute("langfuse.observation.type", "generation")
            span.set_attribute("gen_ai.request.model", self._llm.model)
            span.set_attribute("agent.iteration", iteration)
            span.set_attribute("langfuse.observation.input", _to_json(messages[-1]))

            response = self._llm.complete(system=SYSTEM_PROMPT, tools=tool_specs, messages=messages)

            span.set_attribute("gen_ai.response.model", response.model)
            span.set_attribute("gen_ai.response.finish_reasons", [response.stop_reason])
            span.set_attribute(
                "langfuse.observation.usage_details",
                json.dumps(
                    {
                        "input": response.usage.input_tokens,
                        "output": response.usage.output_tokens,
                        "cache_read_input_tokens": response.usage.cache_read_input_tokens,
                        "cache_creation_input_tokens": response.usage.cache_creation_input_tokens,
                    }
                ),
            )
            span.set_attribute(
                "langfuse.observation.output",
                _to_json({"text": response.text, "tool_calls": [c.__dict__ for c in response.tool_calls]}),
            )
            return response

    def _run_tool(self, call: ToolCall) -> dict[str, Any]:
        with tracer.start_as_current_span(f"tool.{call.name}") as span:
            span.set_attribute("langfuse.observation.type", "tool")
            span.set_attribute("gen_ai.tool.name", call.name)
            span.set_attribute("gen_ai.tool.call.arguments", _to_json(call.input))
            try:
                output = self._tools.execute(call.name, call.input)
                is_error = False
            except ToolError as exc:
                output, is_error = f"Error: {exc}", True
                _mark_error(span, str(exc))
            except Exception as exc:  # a bug in a tool must not crash the conversation
                logger.exception("tool %s crashed", call.name)
                output, is_error = "Error: the tool failed unexpectedly.", True
                _mark_error(span, repr(exc))
            span.set_attribute("gen_ai.tool.call.result", output)

        result: dict[str, Any] = {"type": "tool_result", "tool_use_id": call.id, "content": output}
        if is_error:
            # Tell the model it failed instead of dropping the result; it can retry or explain.
            result["is_error"] = True
        return result


def _mark_error(span: Span, message: str) -> None:
    span.set_status(Status(StatusCode.ERROR, message))
    span.set_attribute("langfuse.observation.level", "ERROR")


def _to_json(value: Any) -> str:
    def default(obj: Any) -> Any:
        if hasattr(obj, "model_dump"):  # SDK content blocks are pydantic models
            return obj.model_dump(exclude_none=True)
        return str(obj)

    return json.dumps(value, default=default)
