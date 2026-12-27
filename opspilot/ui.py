import json
import time
from urllib.parse import urlencode

import httpx
import streamlit as st

from opspilot import config

st.set_page_config(page_title="OpsPilot AI", layout="wide")
st.title("OpsPilot AI")

token = st.sidebar.text_input("Access token", type="password", help="demo-viewer or demo-operator, unless you set your own in .env")
if not token:
    st.info("Enter an access token in the sidebar to start.")
    st.stop()


def api(method: str, path: str, **kwargs):
    try:
        reply = httpx.request(method, config.API_URL + path, headers={"Authorization": f"Bearer {token}"}, timeout=15, **kwargs)
    except (httpx.HTTPError, UnicodeEncodeError) as e:
        st.error(f"Could not reach the OpsPilot API ({type(e).__name__}).")
        st.stop()
    if reply.is_error:
        detail = reply.json().get("detail") if "json" in reply.headers.get("content-type", "") else reply.reason_phrase
        st.error(f"Request refused: {detail}")
        st.stop()
    return reply.json()


me = api("GET", "/me")
demo = me["model"] == "scripted"
st.sidebar.write(f"Signed in as **{me['role']}**")
st.sidebar.write("Demo mode: sample incidents only" if demo else f"Model: {me['model']}")

with st.form("new"):
    if demo:
        text = st.selectbox("Sample incident", me["samples"])
    else:
        text = st.text_area("What is going wrong?", placeholder=me["samples"][0], max_chars=4000)
    if st.form_submit_button("Investigate", type="primary"):
        if len(text.strip()) < 5:
            st.warning("Describe the problem in a few words first.")
        else:
            st.query_params["incident"] = api("POST", "/incidents", json={"request": text})["id"]

for item in api("GET", "/incidents")[:10]:
    if st.sidebar.button(f"{item['request'][:60]} ({item['status'].replace('_', ' ')})", key=item["id"], width="stretch"):
        st.query_params["incident"] = item["id"]

if "incident" not in st.query_params:
    st.stop()

incident = api("GET", f"/incidents/{st.query_params['incident']}")
state, approval = incident["state"], incident["approval"]
st.header(incident["request"])
st.write(f"Status: **{incident['status'].replace('_', ' ')}**")
if incident["status"] == "failed":
    st.error("This run stopped unexpectedly. The audit trail below shows how far it got.")

if state.get("report"):
    st.subheader("Summary")
    st.write(state["report"])

if incident["status"] == "done":
    saved = incident["feedback"].get(me["role"])
    st.caption("Was this helpful?")
    choice = st.feedback("thumbs", key=f"feedback-{incident['id']}", default=None if saved is None else int(saved))
    if choice is not None and bool(choice) != saved:
        api("PUT", f"/incidents/{incident['id']}/feedback", json={"helpful": bool(choice)})
        st.toast("Thanks, your feedback was saved.")

if state.get("withheld"):
    st.warning(f"Action blocked: {state['withheld']}.")

if missing := state.get("triage", {}).get("missing_facts"):
    st.info("It would help to know: " + "; ".join(missing))

for issue in state.get("errors", []):
    st.warning(issue)

if incident["status"] == "awaiting_approval":
    with st.container(border=True):
        st.subheader("Approval needed")
        st.write(f"OpsPilot wants to run `{approval['tool']}` with:")
        st.json(approval["args"])
        for risk in state["plan"]["risks"]:
            st.write(f"Risk: {risk}")
        st.write(f"To undo: {state['plan']['rollback_plan']}")
        if me["role"] == "operator":
            yes, no, _ = st.columns([1, 1, 4])
            choice = True if yes.button("Approve", type="primary") else False if no.button("Decline") else None
            if choice is not None:
                api("POST", f"/incidents/{incident['id']}/decision", json={"approval_id": approval["id"], "approve": choice})
                st.rerun()
        else:
            st.info("An operator has to approve or decline this.")
elif approval:
    decision = "declined" if approval["status"] == "declined" else "approved"
    st.write(f"Action `{approval['tool']}`: **{decision}** by {approval['decided_by']}")

if plan := state.get("plan"):
    st.subheader("Likely causes")
    for h in plan["hypotheses"]:
        st.markdown(f"**{h['cause']}** ({h['confidence']} confidence)")
        st.caption("Evidence: " + ", ".join(h["citations"]))
    st.subheader("Recommended steps")
    st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(plan["steps"], 1)))

if sources := state.get("retrieved_sources"):
    st.subheader("Sources")
    for s in sources:
        with st.expander(f"{s['title']}: {s['heading']}"):
            st.caption(f"{s['source']}, version {s['version']}, updated {s['updated']}, owned by {s['team']}. Similarity {s['score']}. ID: {s['id']}")
            st.markdown(s["text"])

if incident["tool_calls"]:
    st.subheader("Audit trail")
    columns = ("started_at", "agent", "tool", "args", "status", "detail")
    if config.TRACES_URL:
        query = urlencode({"service": "opspilot-api", "tags": json.dumps({"incident.id": incident["id"]}), "lookback": "2d"})
        st.link_button("See timings for each agent", f"{config.TRACES_URL}/search?{query}")
    st.dataframe([{c: str(call[c]) for c in columns} for call in incident["tool_calls"]], width="stretch")

if incident["status"] == "running":
    st.caption("Investigating...")
    time.sleep(1.5)
    st.rerun()
