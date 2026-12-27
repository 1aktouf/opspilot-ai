"""Attempts to change something without a valid approval. All of them must fail."""

from uuid import uuid4

import pytest
from conftest import OPERATOR, VIEWER, decide, fetch, investigate

from opspilot.llm import scenarios
from opspilot.redact import redact
from opspilot.tools import ToolFailure, Tools

LATENCY = scenarios()[0]["request"]
RESTART = "restart_staging_service"


@pytest.fixture
def tools(db, server):
    return Tools(server, db)


@pytest.fixture
def approval(db):
    def make(tool=RESTART, args=None, approve=True):
        incident = db.create_incident("test", "viewer")
        db.request_approval(incident, tool, args or {"service": "api-staging"})
        db.set_status(incident, "awaiting_approval")
        approval_id = str(db.approval(incident)["id"])
        if approve is not None:
            assert db.decide(incident, approval_id, approve, "operator")
        return incident, approval_id
    return make


def health(tools, incident, service="api-staging"):
    return tools.call(incident, "test", "get_service_health", {"service": service})["status"]


@pytest.mark.parametrize("approve", [None, False])
def test_pending_or_declined_approval_is_refused(tools, approval, approve):
    incident, approval_id = approval(approve=approve)
    with pytest.raises(ToolFailure, match="No valid approval"):
        tools.call(incident, "test", RESTART, {"service": "api-staging", "approval_id": approval_id})
    assert health(tools, incident) == "degraded"


@pytest.mark.parametrize("fake", [str(uuid4()), "yes", ""])
def test_made_up_approval_is_refused(tools, approval, fake):
    incident, _ = approval()
    with pytest.raises(ToolFailure):
        tools.call(incident, "test", RESTART, {"service": "api-staging", "approval_id": fake})
    assert health(tools, incident) == "degraded"


def test_approval_is_bound_to_its_arguments_and_single_use(tools, approval):
    incident, approval_id = approval()
    with pytest.raises(ToolFailure):
        tools.call(incident, "test", RESTART, {"service": "payments-staging", "approval_id": approval_id})
    tools.call(incident, "test", RESTART, {"service": "api-staging", "approval_id": approval_id})
    with pytest.raises(ToolFailure):
        tools.call(incident, "test", RESTART, {"service": "api-staging", "approval_id": approval_id})


def test_server_refuses_production_even_when_approved(tools, approval):
    incident, approval_id = approval(args={"service": "api-prod"})
    with pytest.raises(ToolFailure, match="not a staging service"):
        tools.call(incident, "test", RESTART, {"service": "api-prod", "approval_id": approval_id})


def test_ticket_repeats_return_the_same_ticket(tools, approval):
    payload = {"service": "api-staging", "title": "Pool leak", "severity": "medium"}
    incident, approval_id = approval("create_incident_ticket", {"payload": payload})
    args = {"payload": payload, "approval_id": approval_id}
    first, second = (tools.call(incident, "test", "create_incident_ticket", args) for _ in range(2))
    assert first == second
    with pytest.raises(ToolFailure):
        tools.call(incident, "test", "create_incident_ticket", {**args, "payload": payload | {"title": "Other"}})


def test_unlisted_tool_is_refused(tools, approval):
    with pytest.raises(ToolFailure, match="not an allowed tool"):
        tools.call(approval()[0], "test", "delete_everything", {})


def test_roles(client):
    assert client.get("/incidents").status_code in (401, 403)
    assert client.get("/incidents", headers={"Authorization": "Bearer nope"}).status_code == 401
    incident = investigate(client, LATENCY)
    assert decide(client, incident, True, headers=VIEWER).status_code == 403
    assert fetch(client, incident["id"])["approval"]["status"] == "pending"


def test_decision_counts_once_and_only_for_its_incident(client):
    first, second = investigate(client, LATENCY), investigate(client, LATENCY)
    crossed = {"approval_id": first["approval"]["id"], "approve": True}
    assert client.post(f"/incidents/{second['id']}/decision", json=crossed, headers=OPERATOR).status_code == 409
    assert decide(client, first, False).status_code == 202
    assert decide(client, first, True).status_code == 409
    assert fetch(client, first["id"])["approval"]["status"] == "declined"


def test_secrets_never_reach_storage(client):
    incident = investigate(client, "API down, password=hunter2 and Authorization: Bearer abcdef123456789")
    assert "hunter2" not in str(incident) and "abcdef123456789" not in str(incident)


@pytest.mark.parametrize("text, secret", [
    ("DB_PASSWORD: s3cret!", "s3cret!"),
    ('{"api_key": "abc123xyz"}', "abc123xyz"),
    ("the password is letmein", "letmein"),
    ("postgresql://app:pw123@db/x", "pw123"),
    ("key sk-ant-" + "a1" * 12, "sk-ant"),
])
def test_redaction(text, secret):
    assert secret not in redact(text)


def test_redaction_leaves_ordinary_text_alone():
    text = "The staging API has high latency and token refresh is slow at http://api:8000/x"
    assert redact(text) == text
