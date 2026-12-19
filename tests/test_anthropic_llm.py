"""Checks the request we build and how we read the response, with a stub SDK client."""

from types import SimpleNamespace

from app.config import Settings
from app.llm.anthropic_llm import FALLBACK_BETA, AnthropicLLM


def fake_response():
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text="Checking that order."),
            SimpleNamespace(type="tool_use", id="toolu_1", name="get_order", input={"order_id": "4521"}),
        ],
        stop_reason="tool_use",
        model="claude-opus-5-5",
        usage=SimpleNamespace(
            input_tokens=120, output_tokens=30, cache_read_input_tokens=900, cache_creation_input_tokens=0
        ),
    )


class StubCreate:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return fake_response()


def stub_client():
    messages, beta_messages = StubCreate(), StubCreate()
    return SimpleNamespace(messages=messages, beta=SimpleNamespace(messages=beta_messages))


def test_request_uses_fallback_caching_and_adaptive_thinking():
    client = stub_client()
    llm = AnthropicLLM(Settings(refusal_fallback=True), client=client)
    llm.complete(system="sys", tools=[{"name": "t"}], messages=[{"role": "user", "content": "hi"}])

    sent = client.beta.messages.kwargs
    assert client.messages.kwargs is None
    assert sent["model"] == "claude-opus-5-5"
    assert sent["betas"] == [FALLBACK_BETA]
    assert sent["fallbacks"] == "default"
    assert sent["thinking"] == {"type": "adaptive"}
    assert sent["output_config"] == {"effort": "medium"}
    assert sent["cache_control"] == {"type": "ephemeral"}


def test_without_fallback_uses_plain_endpoint():
    client = stub_client()
    AnthropicLLM(Settings(refusal_fallback=False), client=client).complete(system="s", tools=[], messages=[])
    assert client.beta.messages.kwargs is None
    assert "fallbacks" not in client.messages.kwargs


def test_response_is_parsed_and_content_kept_verbatim():
    client = stub_client()
    resp = AnthropicLLM(Settings(), client=client).complete(system="s", tools=[], messages=[])
    assert resp.stop_reason == "tool_use"
    assert resp.text == "Checking that order."
    assert resp.tool_calls[0].name == "get_order"
    assert resp.tool_calls[0].input == {"order_id": "4521"}
    assert resp.usage.cache_read_input_tokens == 900
    # Thinking block must survive, so it can be sent back on the next request.
    assert resp.assistant_content[0].type == "thinking"
