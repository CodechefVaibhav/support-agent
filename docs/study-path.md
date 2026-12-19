# Study path

The order I am learning this repo in: what to read, what to run, what to change and observe.
Each phase adds a section here. Budget about 3 to 4 hours for Phase 1.

Rule of thumb for every step: **read, predict, run, compare**. Before I run anything,
I write down what I expect to happen. The gap between my prediction and the result is
where the learning is.

---

## Phase 1: the agent loop

### Step 1. The big picture (30 min)

Read the learning guide, sections "The running example" and "The request lifecycle, in
call order": https://claude.ai/artifact/Qo7ZtzDGPGGaoFxX1f57HS

Then read `docs/lifecycle.md` (the 16 steps and the diagram), and then `docs/phase-1-agent-loop.md`. It says which of the 16 lifecycle steps exist so far.

Check myself: which steps run before the model is ever called? Which step is the only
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
It lets me watch the loop with no API key and no cost.

### Step 3. Read the code in dependency order (60 min)

Read each file top to bottom. The order goes from the contracts inward to the loop, the
same way I would read a Spring service: interfaces, then implementations, then the
orchestrator, then the controller.

| # | File | What to look for | Java analogy |
| --- | --- | --- | --- |
| 1 | `app/llm/base.py` | `LLMClient` is the only thing the loop knows about a model. `LLMResponse.stop_reason` drives the loop. | An interface plus value objects |
| 2 | `app/tools/registry.py` | A tool is a function plus a JSON Schema. `specs()` sorts by name: why? (answer in the comment) | A command dispatcher |
| 3 | `app/tools/support_tools.py` | The fake data for order 4521. `ToolError` for "not found". | A service with an in-memory repository |
| 4 | `app/agent/prompts.py` | The system prompt. Why must it never contain a date or a user id? | A constant template |
| 5 | `app/agent/loop.py` | **The core.** Trace `_loop` with the #4521 ticket in mind. Find: the step limit, where tool results go back, what happens on a tool error, when the session is saved. | A `while` loop around a strategy object |
| 6 | `app/llm/fake.py` | `ScriptedLLM` (for tests) and `RuleBasedLLM` (for demos). Compare `tool_response()` with what Claude really returns. | Test doubles |
| 7 | `app/llm/anthropic_llm.py` | The real request: adaptive thinking, effort, `cache_control`, refusal fallback. `_to_llm_response` maps SDK blocks to my types. | An adapter |
| 8 | `app/telemetry.py` | Only standard `OTEL_*` variables. No Langfuse-specific code at all. | The OpenTelemetry Java agent config |
| 9 | `app/main.py` | Wiring: `build_llm`, `build_agent`, the `/chat` endpoint. | A `@RestController` plus `@Configuration` |

Then read the tests in `tests/test_agent_loop.py`. Each test is one behaviour of the loop
stated precisely. `test_runs_tools_then_answers` shows the exact message shapes sent on
the second model call.

### Step 3b. Watch one conversation in the VS Code debugger (30 min)

The lifecycle steps (0 to 15) are listed in `docs/lifecycle.md` (explained in the learning guide,
in the table "The request lifecycle, in call order"). This table says where each Phase 1 step lives in the code. I
set a breakpoint on each row and watch the state change. Line numbers drift, so the
method name is the anchor.

| Lifecycle step                              | Where (method, about this line)                                                                                | What I look at when it stops                                                                                          |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Boot up                                     | `app/cli.py` `main`, `build_agent` (22)                                                                        | F11 into `build_agent` to see `SupportAgent` wired from an LLM client and the tool registry, like Spring wiring beans |
| 0. Ingress + trace start                    | `SupportAgent.run` (71)                                                                                        | The root span `agent.request` opens here                                                                              |
| 4. Prompt build                             | `SupportAgent._loop`, `self._tools.specs()` (90)                                                               | `tool_specs` is sorted by name: why does that matter for caching?                                                     |
| 6. Reason                                   | `SupportAgent._loop`, `self._call_llm(...)` (95), then `RuleBasedLLM.complete` in `app/llm/fake.py` (65, the first line inside the method; line 64 is the `def` and only fires once at import)       | `iteration`, `len(messages)`, then `response.stop_reason` after F10                                                   |
| 8. Act                                      | `SupportAgent._loop`, `self._run_tool(...)` (102), then `ToolRegistry.execute` in `app/tools/registry.py` (62) | `name` and `arguments`: the model only asked, my code runs it                                                         |
| 9. Observe                                  | `SupportAgent._loop`, `messages.append(...)` (104)                                                             | `messages` grew by one user message holding all the tool results                                                      |
| 13. Memory write-back (working memory only) | `SupportAgent._loop`, `self._sessions.save(...)` (109)                                                         | Reached only on a complete turn, never on a step-limit stop                                                           |
| 14. Response                                | `SupportAgent.run` returning the `AgentResult`                                                                 | `answer`, `iterations`, `tools_used`, `trace_id`                                                                      |

Not in Phase 1 yet: step 7 (tool guardrail, Phase 3). The "unknown tool" and "missing
argument" checks in `ToolRegistry.execute` are only an early version of it.

How I run it:
1. Trust the folder, and pick `./.venv/bin/python` with "Python: Select Interpreter".
2. Open Run and Debug (Cmd+Shift+D), pick "Agent: one conversation (fake model, no API
   key)" from `.vscode/launch.json`, and press F5. Do not use the editor's play button:
   that runs one file by itself.
3. Before each stop I write down what I expect. F5 continues, F10 steps over, F11 steps in.
4. Panels: Call Stack (which class and method), Variables (`iteration`, `messages`,
   `response.stop_reason`), Debug Console (evaluate `len(messages)`).

What I expect for the #4521 ticket: `iteration` 1, the model asks for both tools, they run,
`messages` goes from 1 to 3 entries, then `iteration` 2 returns `end_turn` and the session
is saved. To watch a failing tool, I change the question to "Where is order 9999?" and
stop at `ToolRegistry.execute`.

### Step 4. Change things and observe (60 to 90 min)

I do these in order and undo each change after (`git checkout -- .`).

1. **See the trace.** Run with `TRACE_TO_CONSOLE=true LLM_PROVIDER=fake python -m app.cli "Where is order 4521?"`.
	   Find the four spans. Which is the parent of the others? Match each to a line in `loop.py`.
2. **Hit the circuit breaker.** Run with `MAX_AGENT_ITERATIONS=1`. Predict the answer first.
   Why does the loop not save this turn to the session?
3. **Watch a tool fail.** Run `"Where is order 9999?"`. Find where `is_error` is set and
   what the model receives. Then look at `test_tool_errors_are_reported_to_the_model`.
4. **Write a test.** In `tests/test_agent_loop.py`, script a model that calls a tool that
   does not exist (`tool_response(("cancel_order", {"order_id": "4521"}))`). What should the
   agent do? I write the assertion before I run it.
5. **Add a tool.** Add `get_tracking_events(order_id)` returning a list of scan events for
   4521. Register it, add a test in `tests/test_tools.py`, and check `specs()` still sorts.
   This is exactly what Phase 3 will move behind an MCP server.
6. **Break the cache on purpose** (needs a real key, see step 5). Put
   `f"Today is {datetime.now()}"` into `SYSTEM_PROMPT`, run the same question twice, and
   compare `cache read` in the CLI output with and without it. (The prompt is short, so
   I may need to add a paragraph of text to cross the minimum cacheable size.)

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

### Step 6. Check myself

I understand Phase 1 when I can answer these without looking:

1. What exactly does the model return when it "uses a tool"? Who actually runs the tool?
2. Why must all tool results go back in one message, and how are they matched to calls?
3. What would break if the assistant turn were rebuilt from its text instead of appended as returned?
4. What stops an agent from looping forever here, and what does the user see?
5. Why does tool order and system prompt stability matter for cost?
6. Which spans would I look at to explain a wrong answer?

---

## Phase 2 onward

Added as each phase lands, with the same six steps.
