# CLAUDE.md

Context for any Claude Code session working in this repo. These are my rules (Vaibhav
Kashyap). They are permanent, and they apply to every phase.

## What this repo is

I am building this customer-support AI agent to **learn how to build industry-grade AI
agents**, one layer per phase, so I understand every component. **Learning is the goal,
not impressing anyone.** I have 15 years of Java and I read Python; explain with
Java/Spring analogies.

Read these before doing anything:
- `docs/journal.md`: every decision so far and the current status.
- `docs/study-path.md`: the order I am studying the code in.
- The current phase page in `docs/` (e.g. `docs/phase-1-agent-loop.md`).

## Permanent rules (never break these)

1. **Never commit, push, merge or open a PR on your own.** I commit manually. Do not run
   `git add`, `git commit`, `git push`, `gh pr create` or `gh pr merge`, even at the end of a task.
2. **Give me the git commands instead,** in the order I should run them, in one copyable
   block, with a short line on what each does. Use a plain commit message I would write
   myself, with no `Co-Authored-By` or "Generated with" lines.
3. **Write in my voice.** Anything written in commands, docs, markdown, comments, commit
   messages or PR text uses first person ("I", "my") as me, Vaibhav Kashyap. Never write
   "you", "the learner" or "the owner" for me, and never put Claude's name in them as the author.
4. **Every step must teach me.** Explain what a change does and why, including the code
   itself, line by line where it is not obvious, and compare it to Java/Spring. If I could
   not explain a step back, it is not done. Prefer a small change I understand over a big one I do not.
5. **Learn, do not impress.** Do not add features, polish or abstractions I did not ask
   for. Simple and understood beats clever and finished.

## How to work here

- One pull request per phase. Do not start the next phase or merge a PR until I say so.
- Every phase updates `docs/study-path.md` (read, run, change, observe steps) and appends to `docs/journal.md`, both in my first-person voice.
- When explaining or changing code, say which lifecycle step it belongs to (steps 0 to 15 are defined in `docs/lifecycle.md`; `docs/phase-1-agent-loop.md` shows which exist so far).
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
