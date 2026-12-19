"""The provider-neutral contract between the agent loop and any model.

Java analogy: an interface (`LLMClient`) with value objects for its result. The loop
depends only on this file, so swapping Claude for an open-weight model later is a new
implementation, not a rewrite.

Conversation format: we use the Anthropic Messages shape (role + content blocks) as the
internal format, because it already models tool calls and tool results explicitly.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    # Tokens served from the prompt cache (cheap) and tokens written to it.
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_input_tokens += other.cache_read_input_tokens
        self.cache_creation_input_tokens += other.cache_creation_input_tokens


@dataclass
class LLMResponse:
    # "tool_use" means the model wants tools run; "end_turn" means it is done.
    # Others: "max_tokens", "refusal".
    stop_reason: str
    text: str
    tool_calls: list[ToolCall]
    # The assistant turn exactly as the provider returned it. It must be appended to the
    # conversation unchanged (it can hold thinking blocks the provider needs back).
    assistant_content: Any
    model: str
    usage: Usage = field(default_factory=Usage)


class LLMClient(Protocol):
    model: str

    def complete(
        self, *, system: str, tools: list[dict[str, Any]], messages: list[dict[str, Any]]
    ) -> LLMResponse: ...
