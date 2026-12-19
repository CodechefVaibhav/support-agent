# Build journal

Decisions and events in order, so anyone (or any Claude session) can pick up the work with
full context. Newest at the bottom. Dates are 2026.

## 19 Dec: goal and plan

- Goal: learn how an AI agent works end to end by building one, step by step. Learning
  comes first; the repo is the by-product.
- Learner background: 15 years of Java. Code is in Python; explanations use Java analogies.
- Learning guide (concepts, the 16-step lifecycle, KV cache, CoALA memory, LangGraph,
  observability, harness choice, phase plan): https://claude.ai/artifact/Qo7ZtzDGPGGaoFxX1f57HS
- Running example: a support agent for an online store. Ticket: "My order #4521 hasn't
  arrived and I think I was charged twice." It needs every component.
- Stack: FastAPI, Anthropic SDK (Claude Opus 5.5), LangGraph from Phase 5, Postgres +
  pgvector from Phase 4, MCP servers for tools from Phase 3, OpenTelemetry to Langfuse,
  pytest evals.
- Harness: our own, so every step is visible. Model kept swappable behind `LLMClient`;
  an open-weight model (DeepSeek, Qwen) can be added later via vLLM or Ollama.
- One pull request per phase. Each phase updates `docs/study-path.md` and this journal.

## 19 Dec: Phase 1 (PR #1)

- Built: hand-written agent loop (`app/agent/loop.py`), provider-neutral model interface,
  Claude client, two read-only tools on fake data, in-memory session store, FastAPI and
  CLI entry points, OpenTelemetry tracing with Langfuse attributes, 23 tests, CI.
- Model request choices: adaptive thinking, effort `medium` (configurable), automatic
  prompt caching, server-side refusal fallback on by default (`REFUSAL_FALLBACK=false` turns it off).
- Langfuse OTLP: endpoint `/api/public/otel/v1/traces`, headers
  `Authorization=Bearer sk-lf-...,langfuse-project-id=<id>,x-langfuse-ingestion-version=4`.
  For local work, `uvx langfuse-lite serve` (no account).
- The Anthropic SDK's own spans are turned off (`open_telemetry=False`) because the loop
  records one span per model call itself.
- Verified: tests pass locally and in CI; offline run with the fake model answers the
  #4521 ticket. Not yet verified: a run against the real Claude API and a live Langfuse UI.
- Status: PR open, CI green, waiting for the learner to study it before merging.
