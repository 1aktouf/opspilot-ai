"""The incident workflow. The graph is the supervisor: it routes between agents and enforces policy."""

import operator
from functools import wraps
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from .db import Database
from .llm import ModelError
from .rag import KnowledgeBase
from .tools import ToolFailure, Tools
from .tracing import tracer

Severity = Literal["low", "medium", "high", "critical"]


class Triage(BaseModel):
    service: str | None = Field(description="Exact name from known_services, or null if unclear")
    severity: Severity
    symptoms: list[str]
    missing_facts: list[str] = Field(description="Facts the engineer should supply, if any")
    search_query: str = Field(description="One sentence to search runbooks with")


class Hypothesis(BaseModel):
    cause: str
    confidence: Literal["low", "medium", "high"]
    citations: list[str] = Field(description="IDs, copied exactly from the evidence keys, that support this cause")


class Restart(BaseModel):
    tool: Literal["restart_staging_service"]
    service: str


class Ticket(BaseModel):
    tool: Literal["create_incident_ticket"]
    service: str
    title: str
    severity: Severity


class Plan(BaseModel):
    hypotheses: list[Hypothesis] = Field(description="Most likely first")
    steps: list[str] = Field(description="Recommended steps for the engineer, in order")
    risks: list[str]
    rollback_plan: str
    action: Restart | Ticket | None = Field(description="The one action OpsPilot should offer to run, or null")


class Report(BaseModel):
    summary: str = Field(description="Three to five plain sentences: what happened, the evidence, what was done, what is next")


class State(TypedDict, total=False):
    incident_id: str
    request: str
    known_services: dict[str, str]
    triage: dict
    retrieved_sources: list[dict]
    observations: dict[str, dict]
    evidence_ok: bool
    plan: dict
    proposed_action: dict | None
    withheld: str | None
    approval_status: str
    tool_results: dict[str, dict]
    verified: bool
    report: str
    errors: Annotated[list[str], operator.add]


def evidence(state: State) -> dict:
    docs = {s["id"]: s["text"] for s in state.get("retrieved_sources", [])}
    return docs | {f"tool:{name}": result for name, result in state.get("observations", {}).items()}


def fallback_report(state: State) -> str:
    """A report built only from recorded facts, used in demo mode and when the model is unavailable."""
    lines = []
    hypotheses = state.get("plan", {}).get("hypotheses", [])
    if hypotheses:
        lines.append(f"Likely cause ({hypotheses[0]['confidence']} confidence): {hypotheses[0]['cause']}")
    elif not state.get("evidence_ok"):
        lines.append("There is not enough evidence in the knowledge base to suggest a cause, so nothing was proposed.")
    else:
        lines.append("No cause could be confirmed from the evidence that was found.")
    action, status = state.get("proposed_action"), state.get("approval_status")
    if action:
        name = f"{action['tool']} on {action['service']}"
        if status == "declined":
            lines.append(f"The proposed action ({name}) was declined, so nothing was changed.")
        elif not state.get("tool_results"):
            lines.append(f"The action ({name}) was approved but did not complete. Check the service before trying again.")
        elif state.get("verified"):
            lines.append(f"The approved action ({name}) ran and the follow-up check passed.")
        else:
            lines.append(f"The approved action ({name}) ran, but the follow-up check did not confirm recovery.")
    elif state.get("withheld"):
        lines.append(f"OpsPilot blocked the proposed action because {state['withheld']}. No changes were made.")
    else:
        lines.append("No changes were made.")
    if state.get("errors"):
        lines.append("Some parts of the investigation had problems; see the issues listed.")
    return " ".join(lines)


def traced(node):
    @wraps(node)
    def run(state: State) -> dict:
        # Pausing for approval raises GraphInterrupt, which is not a failure worth recording.
        with tracer.start_as_current_span(node.__name__, record_exception=False, set_status_on_exception=False):
            return node(state)
    return run


def build_graph(model, kb: KnowledgeBase, tools: Tools, db: Database, checkpointer):
    def triage(state: State) -> dict:
        errors = []
        try:
            known = tools.call(state["incident_id"], "triage", "list_services", {})["services"]
        except ToolFailure as e:
            known, errors = {}, [str(e)]
        try:
            result = model.ask(
                "triage", Triage,
                "Triage the request: identify the affected service, severity, symptoms and any missing facts.",
                {"request": state["request"], "known_services": known},
            ).model_dump()
        except ModelError as e:
            return {"known_services": known, "errors": errors + [str(e)]}
        if result["service"] not in known:
            result["service"] = None
        return {"known_services": known, "triage": result, "errors": errors}

    def knowledge(state: State) -> dict:
        query = state.get("triage", {}).get("search_query") or state["request"]
        try:
            return {"retrieved_sources": kb.search(query)}
        except Exception as e:  # the vector store being down must not lose the rest of the investigation
            return {"retrieved_sources": [], "errors": [f"Knowledge search failed ({type(e).__name__})"]}

    def diagnostics(state: State) -> dict:
        found = state.get("triage", {})
        service, results, errors = found.get("service"), {}, []
        calls = [("search_incident_tickets", {"query": found.get("search_query") or state["request"]})]
        if service:
            calls += [("get_service_health", {"service": service}), ("get_recent_deployments", {"service": service})]
        else:
            errors.append("No known service was identified, so live health was not checked.")
        for name, args in calls:
            try:
                results[name] = tools.call(state["incident_id"], "diagnostics", name, args)
            except ToolFailure as e:
                errors.append(str(e))
        return {"observations": results, "errors": errors}

    def review(state: State) -> dict:
        return {"evidence_ok": bool(state.get("triage") and state["retrieved_sources"])}

    def planner(state: State) -> dict:
        items = evidence(state)
        try:
            plan = model.ask(
                "plan", Plan,
                "Rank the likely causes and recommend steps. Cite evidence IDs for every cause. Offer an action only"
                " when a cited document supports it. restart_staging_service works on staging services only. Anything"
                " else, such as a rollback, belongs in steps for the engineer to do.",
                {"request": state["request"], "triage": state["triage"], "evidence": items, "issues": state["errors"]},
            ).model_dump()
        except ModelError as e:
            return {"proposed_action": None, "errors": [str(e)]}

        errors = []
        for h in plan["hypotheses"]:
            h["citations"] = [c for c in h["citations"] if c in items]
        supported = [h for h in plan["hypotheses"] if h["citations"]]
        if len(supported) < len(plan["hypotheses"]):
            errors.append("Causes without a valid citation were removed.")
        plan["hypotheses"] = supported

        action = plan.pop("action")
        withheld = objection(state, supported, action) if action else None
        return {"plan": plan, "proposed_action": None if withheld else action, "withheld": withheld, "errors": errors}

    def objection(state: State, hypotheses: list[dict], action: dict) -> str | None:
        """Why this action must not even be offered for approval. The MCP server checks again on its side."""
        documents = {s["id"] for s in state["retrieved_sources"]}
        if not any(documents & set(h["citations"]) and h["confidence"] != "low" for h in hypotheses):
            return "no cause has both document support and enough confidence"
        if action["service"] != state["triage"]["service"]:
            return "it targets a different service from the incident"
        if action["tool"] == "restart_staging_service":
            if state["known_services"][action["service"]] != "staging":
                return f"{action['service']} is not a staging service"
            if "get_service_health" not in state["observations"]:
                return "current health could not be checked"
        return None

    def request_approval(state: State) -> dict:
        # Its own step, because LangGraph re-runs an interrupted node from the top when it resumes.
        action = state["proposed_action"]
        if action["tool"] == "create_incident_ticket":
            args = {"payload": {k: v for k, v in action.items() if k != "tool"}}
        else:
            args = {"service": action["service"]}
        db.request_approval(state["incident_id"], action["tool"], args)
        return {}

    def approval_gate(state: State) -> dict:
        interrupt("Waiting for an operator")
        # Trust the recorded decision, never the value the graph was resumed with.
        return {"approval_status": db.approval(state["incident_id"])["status"]}

    def executor(state: State) -> dict:
        approval = db.approval(state["incident_id"])
        try:
            result = tools.call(
                state["incident_id"], "executor", approval["tool"],
                {**approval["args"], "approval_id": str(approval["id"])},
            )
        except ToolFailure as e:
            return {"errors": [str(e)]}
        return {"tool_results": {approval["tool"]: result}}

    def verify(state: State) -> dict:
        if "restart_staging_service" not in state.get("tool_results", {}):
            return {"verified": bool(state.get("tool_results"))}
        try:
            health = tools.call(
                state["incident_id"], "executor", "get_service_health", {"service": state["proposed_action"]["service"]}
            )
        except ToolFailure as e:
            return {"verified": False, "errors": [str(e)]}
        return {"verified": health["status"] == "healthy", "tool_results": state["tool_results"] | {"health_after": health}}

    def reporter(state: State) -> dict:
        keys = ("request", "triage", "plan", "proposed_action", "withheld", "approval_status", "tool_results", "verified", "errors")
        try:
            report = model.ask(
                "report", Report, "Write the incident summary for the engineer.",
                {k: state.get(k) for k in keys} | {"evidence": evidence(state)},
            )
        except ModelError as e:
            return {"report": fallback_report(state), "errors": [str(e)]}
        return {"report": report.summary if report else fallback_report(state)}

    g = StateGraph(State)
    for node in (triage, knowledge, diagnostics, review, planner, request_approval, approval_gate, executor, verify, reporter):
        g.add_node(node.__name__, traced(node))
    g.add_edge(START, "triage")
    g.add_edge("triage", "knowledge")
    g.add_edge("triage", "diagnostics")
    g.add_edge(["knowledge", "diagnostics"], "review")
    g.add_conditional_edges("review", lambda s: "planner" if s["evidence_ok"] else "reporter", ["planner", "reporter"])
    g.add_conditional_edges(
        "planner", lambda s: "request_approval" if s["proposed_action"] else "reporter", ["request_approval", "reporter"]
    )
    g.add_edge("request_approval", "approval_gate")
    g.add_conditional_edges(
        "approval_gate", lambda s: "executor" if s["approval_status"] == "approved" else "reporter", ["executor", "reporter"]
    )
    g.add_edge("executor", "verify")
    g.add_edge("verify", "reporter")
    g.add_edge("reporter", END)
    return g.compile(checkpointer=checkpointer)
