from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app, build_agent


def test_health():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_chat_end_to_end_with_rule_based_model():
    with TestClient(app) as client:
        # Swap in the offline model so the test needs no API key.
        app.state.agent = build_agent(Settings(llm_provider="fake"))
        body = client.post(
            "/chat", json={"message": "My order #4521 hasn't arrived and I think I was charged twice."}
        ).json()

    assert body["tools_used"] == ["get_order", "list_payments"]
    assert "in transit" in body["answer"]
    assert "duplicate" in body["answer"]
    assert body["iterations"] == 2
    assert len(body["trace_id"]) == 32
    assert body["session_id"]


def test_empty_message_rejected():
    with TestClient(app) as client:
        assert client.post("/chat", json={"message": ""}).status_code == 422
