"""Working memory: the conversation so far, per session.

Phase 1 keeps it in process memory. Phase 5 replaces this with LangGraph's Postgres
checkpointer, which also survives restarts and supports pausing for human approval.
"""

import threading
from typing import Any


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, list[dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def history(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._sessions.get(session_id, []))

    def save(self, session_id: str, messages: list[dict[str, Any]]) -> None:
        with self._lock:
            self._sessions[session_id] = list(messages)
