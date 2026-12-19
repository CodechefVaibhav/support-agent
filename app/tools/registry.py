"""Tool registry: the agent's catalogue of actions.

A tool is a plain function plus a JSON Schema that tells the model how to call it.
Java analogy: a service interface method plus its OpenAPI description. The model only
ever *proposes* a call; this registry is where our code decides whether and how to run it.

Phase 3 moves these tools behind MCP servers and adds a permission policy; the loop will
not change, because it only talks to `ToolRegistry`.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


class ToolError(Exception):
    """A tool failed in a way the model should hear about (e.g. order not found)."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[..., Any]
    # Read-only tools are safe to run automatically. Write tools (refunds) will need
    # policy checks and human approval in later phases.
    read_only: bool = True

    def spec(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            # strict: the API guarantees the call's arguments match the schema exactly.
            "strict": True,
        }


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool name: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[dict[str, Any]]:
        # Sorted by name so the tool list is byte-identical on every request.
        # Tools sit at the very start of the prompt, so any reordering would
        # invalidate the prompt cache for everything after them.
        return [self._tools[n].spec() for n in sorted(self._tools)]

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if tool is None:
            raise ToolError(f"Unknown tool '{name}'.")
        _check_required(tool, arguments)
        result = tool.handler(**arguments)
        return json.dumps(result, sort_keys=True)


def _check_required(tool: Tool, arguments: dict[str, Any]) -> None:
    # A light guard. Phase 3 replaces it with full JSON Schema validation and policy checks.
    missing = [k for k in tool.input_schema.get("required", []) if k not in arguments]
    if missing:
        raise ToolError(f"Missing required argument(s) for {tool.name}: {', '.join(missing)}")
    unknown = set(arguments) - set(tool.input_schema.get("properties", {}))
    if unknown:
        raise ToolError(f"Unexpected argument(s) for {tool.name}: {', '.join(sorted(unknown))}")
