# CLAUDE.md

Context for any Claude Code session working in this repo.

## What this repo is

A learning project: a customer-support AI agent built one layer per phase, so the owner
can understand every component of an agent. **Teaching is the priority, not polish.**
The owner has 15 years of Java and reads Python; explain with Java/Spring analogies.

Read these before doing anything:
- `docs/journal.md`: every decision so far and the current status.
- `docs/study-path.md`: the order the owner is studying the code in.
- The current phase page in `docs/` (e.g. `docs/phase-1-agent-loop.md`).

## How to work here

- One pull request per phase. Do not start the next phase or merge a PR until the owner says so.
- Every phase updates `docs/study-path.md` (read, run, change, observe steps) and appends to `docs/journal.md`.
- When you explain or change code, say which lifecycle step it belongs to (steps 0 to 15 in `docs/phase-1-agent-loop.md` and the learning guide).
- Prefer clear, commented code over clever code. Comments explain *why*.
- Tests never call the network or a real model: use `ScriptedLLM` / `RuleBasedLLM` from `app/llm/fake.py`.

## Invariants (break these and cost or correctness suffers)

- `SYSTEM_PROMPT` stays static (no dates, ids, user data): it is part of the cached prefix.
- `ToolRegistry.specs()` stays sorted and deterministic, for the same reason.
- The assistant turn is appended exactly as the model returned it (it can hold thinking blocks).
- All tool results for one turn go back in a single user message, matched by `tool_use_id`; failures carry `is_error: true`.
- Telemetry uses only standard `OTEL_*` environment variables.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
pytest -q
LLM_PROVIDER=fake python -m app.cli "Where is order 4521?"
uvicorn app.main:app --reload
uvx langfuse-lite serve      # local Langfuse UI on :3000
```
