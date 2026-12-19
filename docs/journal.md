# Build journal

Decisions and events in order, so I (or any Claude session working for me) can pick up the work with
full context. Newest at the bottom. Dates are 2026.

## 19 Dec: goal and plan

- Goal: I want to learn how to build industry-grade AI agents by building one, step by
  step. Learning comes first; the repo is the by-product.
- My background: 15 years of Java. Code is in Python; explanations use Java analogies.
- Learning guide (concepts, the 16-step lifecycle, KV cache, CoALA memory, LangGraph,
  observability, harness choice, phase plan): https://claude.ai/artifact/Qo7ZtzDGPGGaoFxX1f57HS
- Running example: a support agent for an online store. Ticket: "My order #4521 hasn't
  arrived and I think I was charged twice." It needs every component.
- Stack: FastAPI, Anthropic SDK (Claude Opus 5.5), LangGraph from Phase 5, Postgres +
  pgvector from Phase 4, MCP servers for tools from Phase 3, OpenTelemetry to Langfuse,
  pytest evals.
- Harness: my own, so every step is visible. Model kept swappable behind `LLMClient`;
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
- Status: PR open, CI green, waiting for me to study it before I merge it.

## 19 Dec: my working rules (permanent)

- I am building this agent to learn how to build industry-grade AI agents. The goal is
  to learn, not to impress, so I must understand every step, including the code.
- Claude never commits, pushes or merges for me. I commit manually, and Claude gives me
  the git commands in order.
- Everything written in commands, docs and markdown is in my first person ("I", Vaibhav
  Kashyap), not "you" and not Claude's voice.
- Recorded in `CLAUDE.md` so every session follows them. Applied to the Phase 1 PR by
  rewriting `CLAUDE.md`, `README.md`, `docs/` and two comments in `app/agent/loop.py`.

## 20 Dec: debugging and the lifecycle page

- I stepped through one conversation ("Where is order 4521?") in the VS Code debugger with
  `.vscode/launch.json`, and wrote the walkthrough as Step 3b in `docs/study-path.md`.
- Lesson: a breakpoint on a `def` or `class` line fires once at import time, not on each
  call. Put it on the first line of the body. F10 steps over a call, F11 steps into it.
- Where the tool name comes from: the model returns it in `response.tool_calls`; the loop
  never chooses it. The loop passes `call.name` to `ToolRegistry.execute`.
- Added `docs/lifecycle.md` with the 16 steps, the diagram, and which step lives where in
  Phase 1. Linked from the README, `CLAUDE.md` and the study path.

## 20 Dec: Phase 1 merged, and where I stopped (resume here after my 9-day break)

### State of the repo
- PR #1 (Phase 1) merged into `main` on 19 Dec 19:05 UTC, merge commit `9bcaac2`. The
  "PR open" status in the Phase 1 entry above is out of date: it is merged.
- Commits in the PR, in order: Phase 1 agent loop, study path + journal + `CLAUDE.md`,
  docs in my voice + working rules, VS Code debug configurations, the 16-step lifecycle
  page. All committed by me. Local `main` was in sync with GitHub and clean when I stopped
  (only untracked `.DS_Store` files).
- 23 tests pass offline. Phase 2 is not started and nothing is in progress.

### What I have done
- Read the learning guide and the 16-step lifecycle (`docs/lifecycle.md`).
- Ran the agent offline with the fake model, and stepped through one conversation
  ("Where is order 4521?") in the VS Code debugger. I covered: boot (`build_agent`,
  `build_llm`), the loop (`SupportAgent._loop`), `RuleBasedLLM.complete` (first call
  returns `tool_use`, second returns `end_turn`), `ToolRegistry.execute`, and the tool
  result going back as one user message.
- Concepts I now understand: the model proposes and my code runs the tool; the tool name
  comes from `response.tool_calls`, never from the loop; `Protocol` is a structural
  interface (no `implements`); F10 steps over, F11 steps into, Shift+F11 steps out; a
  breakpoint on a `def` or `class` line fires once at import time, so I put it on the
  first line of the body (`fake.py:65`, not 64).
- FastAPI and Uvicorn (`app/main.py`): Uvicorn is the server and runs one async event
  loop; plain `def` endpoints run in a thread pool of 40 threads (AnyIO default); the GIL
  does not matter for I/O-bound model calls; more capacity means more worker processes
  (`uvicorn --workers N`) or replicas.

### What I have NOT done yet (do these first)
- `docs/study-path.md` Step 4: the six change-and-observe exercises (see the trace, hit the
  step limit with `MAX_AGENT_ITERATIONS=1`, a failing tool with order 9999, write a test
  for an unknown tool, add `get_tracking_events`, break the prompt cache on purpose).
- Step 5: run against the real Claude API (`ant auth login` or `ANTHROPIC_API_KEY`), and
  look at the traces in a live Langfuse UI (`uvx langfuse-lite serve`). These are the two
  unchecked boxes from the PR.
- Step 6: answer the six self-check questions without looking at the code.
- Not sure I finished reading every file in Step 3. I will skim the table once more.

### How I set up to resume (commands)
```bash
cd /Users/vaibhavkashyap/Documents/github/support-agent
git checkout main && git pull origin main
source .venv/bin/activate
pytest -q                                   # expect: 23 passed
LLM_PROVIDER=fake python -m app.cli "Where is order 4521?"
```
- VS Code: folder trusted, interpreter `./.venv/bin/python` (3.12.16). Debug
  configurations in `.vscode/launch.json`: "Agent: Where is order 4521? (fake model,
  console trace)", "Agent: one conversation (fake model, no API key)", "Agent: one
  conversation (real Claude)", "API server: boot up (fake model)". Pick one in Run and
  Debug (Cmd+Shift+D), then F5. Breakpoints are stored in VS Code, not in the repo, so I
  set them again: `cli.py:22`, `loop.py:71`, `90`, `95`, `102`, `104`, `109`,
  `fake.py:65`, `registry.py:62`, `support_tools.py:55`.

### Decisions I made
- Keep Phase 1 synchronous (`def` endpoints, sync Anthropic client). Revisit async end to
  end around Phase 5, when subagents run in parallel. Making only `chat` an `async def`
  would block the event loop, so it is all or nothing.
- Known gaps I accepted for now: sessions live in memory in one process (breaks with
  several workers; Postgres in Phases 4 and 5), and `/chat` trusts the `user_id` the caller
  sends (Phase 2 takes it from an authenticated token).
- As an FDE I do not need to know every line. I must know cold: the loop shape and step
  limit, who decides what runs, tool errors going back to the model, the unchanged
  assistant turn, the provider-neutral interface, prompt order and caching, and how to
  read a trace. The rest I need to be able to find fast.

### Small things pending
- Ignore `.DS_Store` in `.gitignore` (optional, offered, not done).
- A self-test of questions in Step 6 of the study path (offered, not written).
- Remote branch `phase-1-agent-loop` may still exist on GitHub; deleting it is optional.

### Next: Phase 2, the pre-LLM layer (not started)
- Scope from the README: input guardrails, regex extraction, intent router, FAQ cache,
  all with zero model calls. Lifecycle steps 1 and 2.
- I want Claude to start by explaining the design and asking me the key decisions, before
  writing any code. One PR for the whole phase.
- Open questions to settle first: which input checks (size limit already exists; PII
  masking, prompt-injection screen, rate limit), regex rules versus a small classifier for
  intents, and how a FAQ cache can work in Phase 2 when embeddings and pgvector only
  arrive in Phase 4 (exact or keyword match first?).
- My working rules are in `CLAUDE.md` and still apply: Claude never commits, gives me the
  git commands, writes in my voice, and explains every step so I understand it.
