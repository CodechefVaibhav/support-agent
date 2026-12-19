import json

from app.agent.loop import REFUSAL_REPLY, STEP_LIMIT_REPLY, SupportAgent
from app.llm.base import LLMResponse
from app.llm.fake import ScriptedLLM, text_response, tool_response
from app.tools.support_tools import build_registry


def make_agent(responses, max_iterations=8):
    llm = ScriptedLLM(responses)
    return SupportAgent(llm=llm, tools=build_registry(), max_iterations=max_iterations), llm


def test_answers_directly_without_tools():
    agent, llm = make_agent([text_response("Hello! How can I help?")])
    result = agent.run("hi", session_id="s1")
    assert result.answer == "Hello! How can I help?"
    assert result.iterations == 1
    assert result.tools_used == []
    assert len(llm.requests) == 1


def test_runs_tools_then_answers():
    agent, llm = make_agent(
        [
            tool_response(("get_order", {"order_id": "4521"}), ("list_payments", {"order_id": "4521"})),
            text_response("Your order is on the way and you were charged twice."),
        ]
    )
    result = agent.run("Order #4521 is late and I was charged twice", session_id="s1")

    assert result.answer.startswith("Your order is on the way")
    assert result.iterations == 2
    assert result.tools_used == ["get_order", "list_payments"]

    # Second request: user, assistant(tool_use x2), user(tool_result x2), in that order.
    second = llm.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    tool_uses = second[1]["content"]
    tool_results = second[2]["content"]
    assert [r["tool_use_id"] for r in tool_results] == [u["id"] for u in tool_uses]
    assert json.loads(tool_results[0]["content"])["status"] == "in_transit"
    assert all("is_error" not in r for r in tool_results)


def test_tool_errors_are_reported_to_the_model():
    agent, llm = make_agent(
        [tool_response(("get_order", {"order_id": "9999"})), text_response("I couldn't find that order.")]
    )
    agent.run("Where is order 9999?", session_id="s1")
    result_block = llm.requests[1]["messages"][2]["content"][0]
    assert result_block["is_error"] is True
    assert "not found" in result_block["content"]


def test_step_limit_stops_a_looping_model():
    looping = [tool_response(("get_order", {"order_id": "4521"})) for _ in range(3)]
    agent, _ = make_agent(looping, max_iterations=3)
    result = agent.run("Where is 4521?", session_id="s1")
    assert result.answer == STEP_LIMIT_REPLY
    assert result.stop_reason == "max_iterations"


def test_refusal_gets_a_safe_reply():
    refusal = LLMResponse(stop_reason="refusal", text="", tool_calls=[], assistant_content=[], model="m")
    agent, _ = make_agent([refusal])
    assert agent.run("something disallowed", session_id="s1").answer == REFUSAL_REPLY


def test_session_history_is_kept_between_turns():
    agent, llm = make_agent([text_response("Which order?"), text_response("Thanks, looking at 4521.")])
    agent.run("My order is late", session_id="s1")
    agent.run("It's 4521", session_id="s1")
    second = llm.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[0]["content"] == "My order is late"


def test_sessions_are_isolated():
    agent, llm = make_agent([text_response("a"), text_response("b")])
    agent.run("first", session_id="s1")
    agent.run("second", session_id="s2")
    assert len(llm.requests[1]["messages"]) == 1


def test_one_trace_with_a_span_per_step(spans):
    agent, _ = make_agent(
        [tool_response(("get_order", {"order_id": "4521"})), text_response("On its way.")]
    )
    result = agent.run("Where is 4521?", session_id="s1", user_id="u1")

    finished = spans.get_finished_spans()
    names = [s.name for s in finished]
    assert names == ["llm.call", "tool.get_order", "llm.call", "agent.request"]
    assert len({s.context.trace_id for s in finished}) == 1
    assert format(finished[0].context.trace_id, "032x") == result.trace_id

    root = finished[-1]
    assert root.attributes["langfuse.session.id"] == "s1"
    assert root.attributes["langfuse.user.id"] == "u1"
    assert finished[0].attributes["langfuse.observation.type"] == "generation"
    assert finished[1].attributes["langfuse.observation.type"] == "tool"
