"""The live-model path, against a fake HTTP transport."""

import json

import anthropic
import httpx2
import pytest

from opspilot.graph import Triage
from opspilot.llm import ClaudeModel, ModelError

GOOD = json.dumps({"service": None, "severity": "low", "symptoms": [], "missing_facts": [], "search_query": "q"})


def message(text, stop="end_turn"):
    return httpx2.Response(200, json={
        "id": "m", "type": "message", "role": "assistant", "model": "x", "stop_reason": stop, "stop_sequence": None,
        "content": [{"type": "text", "text": text}] if text else [], "usage": {"input_tokens": 1, "output_tokens": 1},
    })


def ask(*replies):
    queue, sent = iter(replies), []
    model = ClaudeModel("claude-opus-5-6")

    def reply(request):
        sent.append(json.loads(request.content))
        return next(queue)

    transport = httpx2.Client(transport=httpx2.MockTransport(reply))
    model.client = anthropic.Anthropic(api_key="test", max_retries=0, http_client=transport)
    return model.ask("triage", Triage, "task", {"request": "r"}), sent


def test_valid_answer():
    answer, sent = ask(message(GOOD))
    assert answer.search_query == "q"
    assert sent[0]["output_config"]["format"]["type"] == "json_schema"


def test_schema_miss_is_sent_once_more():
    answer, sent = ask(message('{"serv', "schema_enforcement_failed"), message(GOOD))
    assert answer.severity == "low" and len(sent) == 2


@pytest.mark.parametrize("replies", [
    [message("", "refusal")],
    [message("{}"), message("{}")],
    [message(GOOD, "max_tokens"), message(GOOD, "max_tokens")],
    [httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "no"}})],
])
def test_unusable_answers_raise_model_error(replies):
    with pytest.raises(ModelError):
        ask(*replies)


def test_missing_credentials_are_explained(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    with pytest.raises(ModelError, match="no Claude credentials"):
        ClaudeModel("claude-opus-5-6").ask("triage", Triage, "task", {"request": "r"})
