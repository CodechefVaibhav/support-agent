# support-agent

A customer-support AI agent I am building one layer at a time, to learn what an
industry-grade agent is made of: guardrails, routing without the LLM, memory and RAG on
pgvector, tools over MCP, LangGraph orchestration with checkpoints and human approval,
OpenTelemetry tracing into Langfuse, and evals in CI.

The running example is one support ticket:

> "My order #4521 hasn't arrived and I think I was charged twice. Can you sort it out?"

It needs every component: two sub-tasks, private data behind tools, company policy,
customer history, a money-moving action that needs approval, and an answer you can test.

## How a prompt flows through the agent

```text
Before the LLM (plain code)      Agent loop (model picks the path)          After
---------------------------      ---------------------------------          -----
ingress + trace start            plan                                       output guardrails
input guardrails          --->   LLM reason -> tool guard -> act     --->   memory write-back
routing (regex, intents)           ^                        |               respond + feedback
memory + RAG                       +---- observe/checkpoint +
prompt build                     human approval for risky actions
                                 subagents for parallel sub-tasks

Tracing (OpenTelemetry -> Langfuse) wraps every step. Evals replay the pipeline in CI.
```

## Roadmap

| Phase | What lands | Status |
| --- | --- | --- |
| 1 | FastAPI, hand-written agent loop, two tools, tracing into Langfuse | in review |
| 2 | Input guardrails, regex extraction, intent router, FAQ cache (zero LLM calls) | planned |
| 3 | Orders and Payments as MCP servers, tool permission policy, schema validation | planned |
| 4 | Postgres + pgvector: policy RAG, CoALA episodic and semantic memory | planned |
| 5 | LangGraph: planner, parallel subagents, Postgres checkpoints, human approval | planned |
| 6 | Output guardrails, prompt-injection tests, audit log | planned |
| 7 | Scenario evals with rule and LLM graders, run on every PR | planned |

Each phase adds a page in [`docs/`](docs/) that explains what changed. The 16 lifecycle steps I number everything by are in [`docs/lifecycle.md`](docs/lifecycle.md).

**My study order:** [`docs/study-path.md`](docs/study-path.md) lists what I read, run, change and observe, in order. [`docs/journal.md`](docs/journal.md) records every decision so far.

## Quick start

Requires Python 3.12+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env

# Model credentials: browser sign-in, or set ANTHROPIC_API_KEY in .env
ant auth login

# Optional: a local Langfuse to see traces, no account needed
uvx langfuse-lite serve          # UI at http://localhost:3000

# Run the API
uvicorn app.main:app --reload
curl -s localhost:8000/chat -H 'content-type: application/json' \
  -d '{"message": "My order #4521 hasn'\''t arrived and I think I was charged twice."}'

# Or from the terminal
python -m app.cli "Where is order 4521?"
```

No API key yet? Set `LLM_PROVIDER=fake` to run the whole pipeline with a rule-based
stand-in model.

Run the tests (no key or network needed):

```bash
pytest -q
```

## Layout

```text
app/
  main.py          HTTP entry point (/chat, /health)
  cli.py           terminal entry point
  config.py        all settings, from env or .env
  telemetry.py     OpenTelemetry setup (OTLP -> Langfuse)
  agent/
    loop.py        the agent loop: reason, act, observe
    prompts.py     system prompt (kept static for prompt caching)
    sessions.py    working memory per session
  llm/
    base.py        provider-neutral LLMClient interface
    anthropic_llm.py  Claude implementation
    fake.py        scripted and rule-based stand-ins for tests and demos
  tools/
    registry.py    tool catalogue and execution
    support_tools.py  get_order, list_payments (fake data for now)
tests/             unit and end-to-end tests
docs/              one page per phase
```
