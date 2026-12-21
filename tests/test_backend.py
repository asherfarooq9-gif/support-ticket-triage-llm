import json

import httpx
import pytest

from ticket_triage.backends import MAX_RESPONSE_BYTES, OpenAIBackend
from ticket_triage.models import Priority, Queue, Review, Routed, Ticket
from ticket_triage.service import Triage

TICKET = Ticket(title="Support", body="A synthetic example ticket.")


def test_live_adapter_uses_structured_responses_with_policy(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assessment = {
        "category": "technical",
        "priority": "high",
        "summary": "Sandbox user reports a blocked integration.",
        "confidence": 0.94,
    }

    def handle(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert request.method == "POST"
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert "Authorization" in request.headers
        assert request.headers["Accept-Encoding"] == "identity"
        assert payload["store"] is False
        assert payload["text"]["format"]["strict"] is True
        assert "tools" not in payload
        assert json.loads(payload["input"][1]["content"]) == TICKET.model_dump()
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {"type": "reasoning"},
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": json.dumps(assessment)}],
                    },
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = Triage(OpenAIBackend(client, api_key="fake", model="test-model")).assess(TICKET)
    assert isinstance(result, Routed)
    assert result.queue == Queue.TECHNICAL
    assert result.assessment.priority == Priority.HIGH


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503),
        httpx.Response(302, headers={"Location": "https://example.invalid"}),
        httpx.Response(200, content=b"x" * (MAX_RESPONSE_BYTES + 1)),
        httpx.Response(200, json={"status": "incomplete"}),
        httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "refusal"}]}],
            },
        ),
        httpx.Response(200, content=b"{"),
    ],
)
def test_failures_become_review(response: httpx.Response) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.openai.com"
        return response

    with httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True) as client:
        result = Triage(OpenAIBackend(client, api_key="fake", model="test-model")).assess(TICKET)
    assert result == Review(reason="provider_failure")


def test_compressed_upstream_response_is_quarantined() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"Content-Encoding": "gzip"}, content=b"not read")

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = Triage(OpenAIBackend(client, api_key="fake", model="test-model")).assess(TICKET)
    assert result == Review(reason="provider_failure")
