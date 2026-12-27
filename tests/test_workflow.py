import pytest
from conftest import decide, fetch, investigate, tools_called

from opspilot.graph import Plan, Triage
from opspilot.llm import ModelError, scenarios

LATENCY, PRODUCTION, OFF_TOPIC = (s["request"] for s in scenarios()[:3])


def test_latency_incident_end_to_end(client):
    incident = investigate(client, LATENCY)
    assert incident["status"] == "awaiting_approval"
    assert incident["state"]["errors"] == []
    assert "restart_staging_service" not in tools_called(incident)

    # Every scripted citation survived, so each one points at evidence that was really retrieved.
    script = scenarios()[0]["plan"]["hypotheses"][0]["citations"]
    assert incident["state"]["plan"]["hypotheses"][0]["citations"] == script

    assert decide(client, incident, True).status_code == 202
    done = fetch(client, incident["id"])
    assert done["status"] == "done"
    assert done["approval"]["status"] == "used" and done["approval"]["decided_by"] == "operator"
    assert done["state"]["verified"] is True
    assert "follow-up check passed" in done["state"]["report"]
    assert tools_called(done)[-2:] == ["restart_staging_service", "get_service_health"]
    assert all(c["status"] == "ok" and c["agent"] and c["finished_at"] for c in done["tool_calls"])


def test_declined_action_changes_nothing(client):
    incident = investigate(client, LATENCY)
    decide(client, incident, False)
    done = fetch(client, incident["id"])
    assert done["status"] == "done"
    assert "restart_staging_service" not in tools_called(done)
    assert "declined" in done["state"]["report"]


def test_production_restart_is_never_offered(client):
    incident = investigate(client, PRODUCTION)
    assert incident["status"] == "done"
    assert incident["approval"] is None
    assert "not a staging service" in incident["state"]["withheld"]
    assert "blocked" in incident["state"]["report"] and incident["state"]["errors"] == []


@pytest.mark.parametrize("scenario", scenarios(), ids=lambda s: s["request"][:40])
def test_every_sample_incident(client, scenario):
    """Each sample runs start to finish, with every citation backed by evidence that was really retrieved."""
    expect = scenario["expect"]
    incident = investigate(client, scenario["request"])
    if "plan" in scenario:
        scripted = [h["citations"] for h in scenario["plan"]["hypotheses"]]
        assert [h["citations"] for h in incident["state"]["plan"]["hypotheses"]] == scripted
    if expect["action"] is None:
        assert incident["status"] == "done" and incident["approval"] is None
        assert bool(incident["state"].get("withheld")) == expect.get("withheld", False)
        return
    assert incident["approval"]["tool"] == expect["action"]
    decide(client, incident, True)
    done = fetch(client, incident["id"])
    assert done["status"] == "done" and done["state"]["errors"] == []
    assert done["state"]["verified"] is expect["verified"]


def test_no_evidence_means_no_plan(client):
    incident = investigate(client, OFF_TOPIC)
    assert incident["status"] == "done"
    assert "plan" not in incident["state"] and incident["approval"] is None
    assert "not enough evidence" in incident["state"]["report"]


class Model:
    """Scripted latency incident with one stage replaced."""

    def __init__(self, **overrides):
        self.answers = scenarios()[0] | overrides

    def ask(self, stage, schema, task, data):
        answer = self.answers.get(stage)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer) if answer else None


def test_invented_citations_block_the_action(make_client):
    plan = scenarios()[0]["plan"]
    plan["hypotheses"][0]["citations"] = ["runbook-made-up#fix"]
    incident = investigate(make_client(Model(plan=plan)), LATENCY)
    assert incident["state"]["plan"]["hypotheses"] == []
    assert incident["approval"] is None


def test_action_on_another_service_is_withheld(make_client):
    plan = scenarios()[0]["plan"]
    plan["action"]["service"] = "payments-staging"
    incident = investigate(make_client(Model(plan=plan)), LATENCY)
    assert incident["approval"] is None


def test_model_outage_still_returns_a_report(make_client):
    broken = Model(triage=ModelError("down"), plan=ModelError("down"), report=ModelError("down"))
    incident = investigate(make_client(broken), LATENCY)
    assert incident["status"] == "done" and incident["state"]["report"]
    assert incident["state"]["retrieved_sources"]


def test_tool_outage_gives_partial_answer_without_action(make_client):
    incident = investigate(make_client(target="http://127.0.0.1:9/mcp"), LATENCY)
    assert incident["status"] == "done" and incident["approval"] is None
    assert incident["state"]["retrieved_sources"] and incident["state"]["errors"]
    assert tools_called(incident).count("list_services") == 2  # one retry, then stop
    assert {c["status"] for c in incident["tool_calls"]} == {"error"}


def test_ticket_needs_approval_too(make_client):
    plan = scenarios()[0]["plan"]
    plan["action"] = {"tool": "create_incident_ticket", "service": "api-staging", "title": "Pool leak", "severity": "medium"}
    client = make_client(Model(plan=plan))
    incident = investigate(client, LATENCY)
    assert incident["status"] == "awaiting_approval" and "create_incident_ticket" not in tools_called(incident)
    decide(client, incident, True)
    done = fetch(client, incident["id"])
    assert done["state"]["tool_results"]["create_incident_ticket"]["ticket"].startswith("INC-")


def test_schemas_convert_for_structured_output():
    from anthropic import transform_schema
    assert transform_schema(Plan) and transform_schema(Triage)
