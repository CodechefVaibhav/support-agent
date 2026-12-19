# The request lifecycle: 16 steps

One customer message passes through 16 steps, numbered 0 to 15. I use these numbers
everywhere (docs, code comments, my debugger notes) so I always know which part of the
agent I am looking at. The full explanation of each step, with the Java analogy, is in the
learning guide, in the table "The request lifecycle, in call order":
https://claude.ai/artifact/Qo7ZtzDGPGGaoFxX1f57HS

## The picture

![Only a few steps call the model; the rest is plain code](images/lifecycle-diagram.png)

How I read it:
- The top row runs **before** the model, and it is plain code: ingress, input guard, route,
  memory + RAG, prompt build.
- The shaded middle box is the **agent loop**. This is the only place the model picks the
  path, and it repeats until the model says it is done.
- The blue boxes are the steps that call the model: Plan, LLM reason, Subagents.
- The bottom row runs **after** the loop, and it is plain code again: output guard, memory
  write, respond.
- Tracing wraps every step (OpenTelemetry spans sent to Langfuse), and evals replay the
  whole pipeline offline in CI.

## The 16 steps and where they are in Phase 1

| # | Step | Exists in Phase 1? | Where in the code |
| --- | --- | --- | --- |
| 0 | Ingress + trace start | yes | `app/main.py` `chat`, `SupportAgent.run` (opens the `agent.request` span) |
| 1 | Input guardrails | no (Phase 2) | |
| 2 | Deterministic pre-processing (regex, intent router) | no (Phase 2) | |
| 3 | Context assembly (memory + RAG) | no (Phase 4) | |
| 4 | Prompt build | yes | `app/agent/prompts.py`, `ToolRegistry.specs()` |
| 5 | Planning | no (Phase 5) | |
| 6 | Agent loop: reason | yes | `SupportAgent._call_llm`, then `LLMClient.complete` |
| 7 | Agent loop: tool guardrail | no (Phase 3) | only a small early check in `ToolRegistry.execute` |
| 8 | Agent loop: act | yes | `SupportAgent._run_tool`, `ToolRegistry.execute` |
| 9 | Agent loop: observe + checkpoint | yes | `SupportAgent._loop` (appends the tool results) |
| 10 | Subagents | no (Phase 5) | |
| 11 | Human in the loop | no (Phase 5) | |
| 12 | Output guardrails | no (Phase 6) | |
| 13 | Memory write-back | no (Phase 4) | Phase 1 only saves working memory: `InMemorySessionStore.save` |
| 14 | Response + feedback | yes | the `/chat` response, which includes the `trace_id` |
| 15 | Evals (offline, CI) | no (Phase 7) | |

Each phase fills in more of the "no" rows. When a phase lands, I update the last two columns.

## How I use it

- When I stop at a breakpoint, I say which step I am in (see Step 3b in `docs/study-path.md`).
- When I read a new file, I ask: which step does this belong to, and is it plain code or
  a model call?
- Only steps 5, 6 and 10 call the model. Everything else is ordinary backend code that I
  can test without one.
