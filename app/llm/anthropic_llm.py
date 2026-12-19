"""Claude implementation of LLMClient, using the official Anthropic Python SDK.

Credentials: the zero-argument client reads ANTHROPIC_API_KEY, or a profile created
with `ant auth login`.
"""

from typing import Any

import anthropic

from app.config import Settings
from app.llm.base import LLMResponse, ToolCall, Usage

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicLLM:
    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self.model = settings.anthropic_model
        self._effort = settings.anthropic_effort
        self._max_tokens = settings.anthropic_max_tokens
        self._refusal_fallback = settings.refusal_fallback
        # open_telemetry=False: the SDK can emit its own spans, but the agent loop already
        # records one span per model call with the attributes Langfuse reads. Turning the
        # SDK spans off avoids two spans for the same call.
        self._client = client or anthropic.Anthropic(open_telemetry=False)

    def complete(
        self, *, system: str, tools: list[dict[str, Any]], messages: list[dict[str, Any]]
    ) -> LLMResponse:
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self._max_tokens,
            "system": system,
            "tools": tools,
            "messages": messages,
            # Adaptive thinking: the model decides how much to reason before acting.
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": self._effort},
            # Prompt caching: reuse the provider's KV cache for the unchanged prefix
            # (tools, then system, then earlier turns). Every loop iteration resends the
            # whole conversation, so this is where caching pays off.
            "cache_control": {"type": "ephemeral"},
        }
        if self._refusal_fallback:
            response = self._client.beta.messages.create(
                **request, betas=[FALLBACK_BETA], fallbacks="default"
            )
        else:
            response = self._client.messages.create(**request)
        return _to_llm_response(response)


def _to_llm_response(response: Any) -> LLMResponse:
    text_parts: list[str] = []
    tool_calls: list[ToolCall] = []
    for block in response.content:
        if block.type == "text":
            text_parts.append(block.text)
        elif block.type == "tool_use":
            tool_calls.append(ToolCall(id=block.id, name=block.name, input=dict(block.input)))

    u = response.usage
    usage = Usage(
        input_tokens=u.input_tokens or 0,
        output_tokens=u.output_tokens or 0,
        cache_read_input_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        cache_creation_input_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
    )
    return LLMResponse(
        stop_reason=response.stop_reason,
        text="".join(text_parts),
        tool_calls=tool_calls,
        assistant_content=response.content,
        model=response.model,
        usage=usage,
    )
