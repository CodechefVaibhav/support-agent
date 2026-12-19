# Study path

The order to learn this repo in: what to read, what to run, what to change and observe.
Each phase adds a section here. Budget about 3 to 4 hours for Phase 1.

Rule of thumb for every step: **read, predict, run, compare**. Before you run anything,
write down what you expect to happen. The gap between your prediction and the result is
where the learning is.

---

## Phase 1: the agent loop

### Step 1. The big picture (30 min)

Read the learning guide, sections "The running example" and "The request lifecycle, in
call order": https://claude.ai/artifact/Qo7ZtzDGPGGaoFxX1f57HS

Then read `docs/phase-1-agent-loop.md`. It says which of the 16 lifecycle steps exist so far.

Check yourself: which steps run before the model is ever called? Which step is the only
one where the model controls the flow?

### Step 2. Get it running offline (15 min)

```bash
git clone https://github.com/CodechefVaibhav/support-agent && cd support-agent
git checkout phase-1-agent-loop        # until PR 1 is merged
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                               # expect: 23 passed
LLM_PROVIDER=fake python -m app.cli "My order #4521 hasn't arrived and I think I was charged twice."
```

`LLM_PROVIDER=fake` swaps in `RuleBasedLLM`, a few if-statements pretending to be a model.
It lets you watch the loop with no API key and no cost.

### Step 3. Read the code in dependency order (60 min)

Read each file top to bottom. The order goes from the contracts inward to the loop, the
same way you would read a Spring service: interfaces, then implementations, then the
orchestrator, then the controller.

| # | File | What to look for | Java analogy |
| --- | --- | --- | --- |
| 1 | `app/llm/base.py` | `LLMClient` is the only thing the loop knows about a model. `LLMResponse.stop_reason` drives the loop. | An interface plus value objects |
| 2 | `app/tools/registry.py` | A tool is a function plus a JSON Schema. `specs()` sorts by name: why? (answer in the comment) | A command dispatcher |
| 3 | `app/tools/support_tools.py` | The fake data for order 4521. `ToolError` for "not found". | A service with an in-memory repository |
| 4 | `app/agent/prompts.py` | The system prompt. Why must it never contain a date or a user id? | A constant template |
| 5 | `app/agent/loop.py` | **The core.** Trace `_loop` with the #4521 ticket in mind. Find: the step limit, where tool results go back, what happens on a tool error, when the session is saved. | A `while` loop around a strategy object |
| 6 | `app/llm/fake.py` | `ScriptedLLM` (for tests) and `RuleBasedLLM` (for demos). Compare `tool_response()` with what Claude really returns. | Test doubles |
| 7 | `app/llm/anthropic_llm.py` | The real request: adaptive thinking, effort, `cache_control`, refusal fallback. `_to_llm_response` maps SDK blocks to our types. | An adapter |
| 8 | `app/telemetry.py` | Only standard `OTEL_*` variables. No Langfuse-specific code at all. | The OpenTelemetry Java agent config |
| 9 | `app/main.py` | Wiring: `build_llm`, `build_agent`, the `/chat` endpoint. | A `@RestController` plus `@Configuration` |

Then read the tests in `tests/test_agent_loop.py`. Each test is one behaviour of the loop
stated precisely. `test_runs_tools_then_answers` shows the exact message shapes sent on
the second model call.

### Step 4. Change things and observe (60 to 90 min)

Do these in order. Undo each change after (`git checkout -- .`).

1. **See the trace.** Run with `TRACE_TO_CONSOLE=true LLM_PROVIDER=fake python -m app.cli "Where is order 4521?"`.
   Find the four spans. Which is the parent of the others? Match each to a line in `loop.py`.
2. **Hit the circuit breaker.** Run with `MAX_AGENT_ITERATIONS=1`. Predict the answer first.
   Why does the loop not save this turn to the session?
3. **Watch a tool fail.** Run `"Where is order 9999?"`. Find where `is_error` is set and
   what the model receives. Then look at `test_tool_errors_are_reported_to_the_model`.
4. **Write a test.** In `tests/test_agent_loop.py`, script a model that calls a tool that
   does not exist (`tool_response(("cancel_order", {"order_id": "4521"}))`). What should the
   agent do? Write the assertion before you run it.
5. **Add a tool.** Add `get_tracking_events(order_id)` returning a list of scan events for
   4521. Register it, add a test in `tests/test_tools.py`, and check `specs()` still sorts.
   This is exactly what Phase 3 will move behind an MCP server.
6. **Break the cache on purpose** (needs a real key, see step 5). Put
   `f"Today is {datetime.now()}"` into `SYSTEM_PROMPT`, run the same question twice, and
   compare `cache read` in the CLI output with and without it. (The prompt is short, so
   you may need to add a paragraph of text to cross the minimum cacheable size.)

### Step 5. Run it with the real model (30 min)

```bash
ant auth login                   # or put ANTHROPIC_API_KEY in .env
cp .env.example .env             # LLM_PROVIDER=anthropic
uvx langfuse-lite serve          # in a second terminal; UI on http://localhost:3000
python -m app.cli "My order #4521 hasn't arrived and I think I was charged twice."
```

Observe:
- How many iterations did Claude take? Did it call both tools in one turn (parallel tool
  use) or one at a time?
- Open the trace in Langfuse. Look at each `llm.call`: input, output, token usage.
- Set `ANTHROPIC_EFFORT=low` and run again. Compare tokens, latency and answer quality.
- Ask something off-topic ("write me a poem"). What does the system prompt make it do?

### Step 6. Check yourself

You understand Phase 1 when you can answer these without looking:

1. What exactly does the model return when it "uses a tool"? Who actually runs the tool?
2. Why must all tool results go back in one message, and how are they matched to calls?
3. What would break if the assistant turn were rebuilt from its text instead of appended as returned?
4. What stops an agent from looping forever here, and what does the user see?
5. Why does tool order and system prompt stability matter for cost?
6. Which spans would you look at to explain a wrong answer?

---

## Phase 2 onward

Added as each phase lands, with the same six steps.
