"""Stand-in model clients that need no API key.

- ScriptedLLM replays a fixed list of responses. Tests use it to drive the loop exactly.
- RuleBasedLLM imitates a model with a few if-statements, so `LLM_PROVIDER=fake` runs the
  whole pipeline (API, loop, tools, tracing) offline. It is deliberately dumb: it shows
  the *shape* of an agent conversation, not intelligence.
"""

import itertools
import json
import re
from collections.abc import Iterable
from typing import Any

from app.llm.base import LLMResponse, ToolCall, Usage

_ids = itertools.count(1)


def text_response(text: str, model: str = "fake") -> LLMResponse:
    return LLMResponse(
        stop_reason="end_turn",
        text=text,
        tool_calls=[],
        assistant_content=[{"type": "text", "text": text}],
        model=model,
        usage=Usage(input_tokens=10, output_tokens=len(text.split())),
    )


def tool_response(*calls: tuple[str, dict[str, Any]], model: str = "fake") -> LLMResponse:
    tool_calls = [ToolCall(id=f"toolu_fake_{next(_ids)}", name=n, input=i) for n, i in calls]
    content = [
        {"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in tool_calls
    ]
    return LLMResponse(
        stop_reason="tool_use",
        text="",
        tool_calls=tool_calls,
        assistant_content=content,
        model=model,
        usage=Usage(input_tokens=10, output_tokens=5),
    )


class ScriptedLLM:
    model = "scripted"

    def __init__(self, responses: Iterable[LLMResponse]) -> None:
        self._responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def complete(self, *, system, tools, messages) -> LLMResponse:
        # Deep-copy what we were sent so tests can inspect each request as it was.
        self.requests.append(json.loads(json.dumps({"system": system, "tools": tools, "messages": messages}, default=str)))
        if not self._responses:
            raise AssertionError("ScriptedLLM ran out of responses")
        return self._responses.pop(0)


class RuleBasedLLM:
    model = "rule-based-fake"

    def complete(self, *, system, tools, messages) -> LLMResponse:
        last = messages[-1]
        # Second pass: tool results came back, so "write" an answer from them.
        if isinstance(last["content"], list) and last["content"] and last["content"][0].get("type") == "tool_result":
            return text_response(self._summarise(last["content"]), self.model)

        user_text = last["content"] if isinstance(last["content"], str) else ""
        match = re.search(r"#?(\d{3,})", user_text)
        if not match:
            return text_response("Could you share your order number so I can look into it?", self.model)

        order_id = match.group(1)
        calls: list[tuple[str, dict[str, Any]]] = [("get_order", {"order_id": order_id})]
        if re.search(r"charg|bill|pay|refund", user_text, re.I):
            calls.append(("list_payments", {"order_id": order_id}))
        return tool_response(*calls, model=self.model)

    @staticmethod
    def _summarise(results: list[dict[str, Any]]) -> str:
        lines = []
        for r in results:
            if r.get("is_error"):
                lines.append(f"I couldn't complete a lookup: {r['content']}")
                continue
            data = json.loads(r["content"])
            if "status" in data:
                lines.append(
                    f"Order {data['order_id']} is {data['status'].replace('_', ' ')} with "
                    f"{data['carrier']}, expected by {data['estimated_delivery']}."
                )
            elif "payments" in data:
                captured = [p for p in data["payments"] if p["status"] == "captured"]
                if len(captured) > 1:
                    lines.append(
                        f"I can see {len(captured)} charges of {captured[0]['amount']} "
                        f"{captured[0]['currency']}; one looks like a duplicate."
                    )
                else:
                    lines.append("I can see a single charge for this order, no duplicate.")
        return " ".join(lines)
