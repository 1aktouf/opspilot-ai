from conftest import OPERATOR, VIEWER, fetch, investigate

from opspilot.llm import scenarios


def rate(client, incident, helpful, headers=VIEWER):
    return client.put(f"/incidents/{incident['id']}/feedback", json={"helpful": helpful}, headers=headers).status_code


def test_each_role_has_one_vote_and_can_change_it(client):
    incident = investigate(client, scenarios()[1]["request"])
    assert incident["status"] == "done" and incident["feedback"] == {}
    assert [rate(client, incident, True), rate(client, incident, False), rate(client, incident, True, OPERATOR)] == [200] * 3
    assert fetch(client, incident["id"])["feedback"] == {"viewer": False, "operator": True}


def test_feedback_waits_until_the_incident_is_done(client):
    incident = investigate(client, scenarios()[0]["request"])
    assert incident["status"] == "awaiting_approval"
    assert rate(client, incident, True) == 409
    assert rate(client, incident, True, headers={}) in (401, 403)
