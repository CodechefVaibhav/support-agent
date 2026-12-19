# Phase 1: the agent loop, by hand

Phase 1 builds the smallest real agent: an HTTP endpoint, a model, two tools, and the
loop that ties them together, with every step traced. No agent framework yet, on purpose.
When Phase 5 moves to LangGraph, you will know exactly what the graph does for you.

## Which lifecycle steps exist now

| Step | Where | Notes |
| --- | --- | --- |
| 0. Ingress + trace start | `app/main.py`, `agent.request` span in `app/agent/loop.py` | Session and user ids go on the root span |
| 4. Prompt build | `app/agent/prompts.py`, `ToolRegistry.specs()` | Static system prompt, tools sorted by name |
| 6. Reason | `SupportAgent._call_llm` | One `llm.call` span per iteration |
| 8. Act | `SupportAgent._run_tool`, `app/tools/` | One `tool.<name>` span per call |
| 9. Observe | `SupportAgent._loop` | Tool results appended, loop repeats |
| 14. Respond | `/chat` response | Includes `trace_id` to find the run in Langfuse |

Not yet: guardrails, routing, memory beyond the current session, RAG, planning,
checkpoints, approval, evals. Those are Phases 2 to 7.

## The loop in 20 lines

From `app/agent/loop.py`, simplified:

```python
messages = [*history, {"role": "user", "content": message}]
for iteration in range(1, max_iterations + 1):
    response = llm.complete(system=SYSTEM_PROMPT, tools=tool_specs, messages=messages)
    messages.append({"role": "assistant", "content": response.assistant_content})

    if response.stop_reason == "tool_use":
        results = [run_tool(call) for call in response.tool_calls]
        messages.append({"role": "user", "content": results})
        continue

    save_session(messages)
    return response.text

return "step limit reached"
```

Things worth noticing, because each one is a real production bug when missed:

- **The model never runs anything.** It returns a *request* to call `get_order`. Our code
  decides whether to run it. Phase 3 puts a permission policy exactly here.
- **All tool results go back in one message,** each matched to its call by `tool_use_id`.
- **Failed tools are reported, not dropped.** The result carries `is_error: true` so the
  model can retry or explain, instead of inventing an answer.
- **The assistant turn is appended unchanged.** It can contain thinking blocks that the
  API needs back on the next request.
- **There is a step limit.** A confused model can call tools forever; the limit is a
  circuit breaker. A half-finished turn is not saved to the session.

Java analogy: a `while` loop around a strategy object (`LLMClient`) and a command
dispatcher (`ToolRegistry`), with each iteration wrapped in a tracing span.

## Model settings and why

`app/llm/anthropic_llm.py` sends:

- `thinking: {"type": "adaptive"}` so the model decides how much to reason per step.
- `output_config.effort` (default `medium`) to trade depth against cost and latency.
- `cache_control: {"type": "ephemeral"}` to turn on prompt caching. Each loop iteration
  resends the whole conversation, so the unchanged prefix (tools, system prompt, earlier
  turns) can be served from the provider's KV cache. Check `cache_read_input_tokens` in
  the `/chat` response or in Langfuse. A prefix shorter than the model's minimum is
  silently not cached, so expect hits once prompts grow in Phase 4.
- Server-side refusal fallback (beta, `REFUSAL_FALLBACK=true`): if the model declines a
  request on safety grounds, the API retries it on a fallback model in the same call.
  Set it to `false` to turn it off.

## Seeing a trace

1. Start a local Langfuse: `uvx langfuse-lite serve` (or use Langfuse Cloud, see `.env.example`).
2. Run a chat and note the `trace_id` in the response.
3. Open http://localhost:3000. The trace shows:

```text
agent.request                 (agent)       session, user, input, final answer
  llm.call                    (generation)  model, tokens, cache hits, tool calls requested
  tool.get_order              (tool)        arguments and JSON result
  tool.list_payments          (tool)
  llm.call                    (generation)  the final answer
```

Tracing uses only standard OpenTelemetry environment variables, so the same code can send
spans to Jaeger, Tempo or an OTel Collector instead.

## Try it

```bash
python -m app.cli "My order #4521 hasn't arrived and I think I was charged twice."
python -m app.cli "Where is order 9999?"     # watch the tool error flow back to the model
LLM_PROVIDER=fake python -m app.cli "Where is order 4522?"
```

## Tests

`pytest -q` runs 23 tests with no network: tool behaviour, the loop driven by a scripted
model (tool round trips, errors, step limit, refusals, session history), the exact
request sent to the Anthropic SDK, the trace shape, and the HTTP API end to end.
