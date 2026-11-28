import json

import httpx
import pytest
from pydantic import BaseModel

from forge.model import GROQ_MODEL, Budget, Groq, ModelError, strict_schema
from forge.schemas import AgentDecision


def test_strict_schema_requires_nested_defaulted_fields():
    class Nested(BaseModel):
        topic: str = "policy"

    class Top(BaseModel):
        children: list[Nested]

    schema = strict_schema(Top.model_json_schema())
    assert schema["required"] == ["children"]
    assert schema["properties"]["children"]["items"] == {"$ref": "#/$defs/Nested"}
    nested = schema["$defs"]["Nested"]
    assert nested["required"] == ["topic"] and nested["additionalProperties"] is False
    assert nested["properties"]["topic"] == {"type": "string"}


def use_transport(model, handler):
    original = model.client
    model.client = httpx.Client(base_url=original.base_url, headers=original.headers,
                                transport=httpx.MockTransport(handler))
    original.close()


def test_groq_retries_then_validates_and_meters(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-test-key")
    pauses = []
    monkeypatch.setattr("forge.model.time.sleep", pauses.append)
    requests = []

    def handler(request):
        assert request.headers["Authorization"] == "Bearer fake-test-key"
        requests.append(request)
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": GROQ_MODEL}]})
        if len(requests) == 2:
            return httpx.Response(429, headers={"Retry-After": "2"})
        payload = json.loads(request.content)
        assert request.url.path == "/openai/v1/chat/completions"
        assert payload["model"] == GROQ_MODEL
        assert payload["response_format"]["json_schema"]["strict"]
        assert payload["max_completion_tokens"] > 100
        return httpx.Response(200, json={
            "usage": {"prompt_tokens": 53, "completion_tokens": 19},
            "choices": [{"message": {"content": '{"passage_ids":["P1"]}'}}],
        })

    client = Groq()
    use_transport(client, handler)
    try:
        assert client.available()
        assert client.ask("Select a passage", {"passage": "Test data"}, AgentDecision).passage_ids == ["P1"]
        assert pauses == [2]
        assert client.budget.calls == 2
        assert client.budget.input_tokens == 53 and client.budget.output_tokens == 19
    finally:
        client.close()


def test_groq_stops_when_rate_limit_outlasts_run_budget(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-test-key")
    client = Groq(budget=Budget(seconds=8))
    use_transport(client, lambda request: httpx.Response(429, headers={"Retry-After": "60"}))
    try:
        with pytest.raises(ModelError, match="free quota"):
            client.ask("Select a passage", {"passage": "Test data"}, AgentDecision)
        assert client.budget.calls == 1
    finally:
        client.close()


def test_groq_no_key_is_offline(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = Groq()
    try:
        assert not client.available()
        with pytest.raises(ModelError, match="GROQ_API_KEY"):
            client.ask("Select a passage", {}, AgentDecision)
    finally:
        client.close()
