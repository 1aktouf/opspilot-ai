"""HTTP API. Roles and approvals are checked here and in Postgres, never in the UI alone."""

import hmac
import logging
import os
from typing import Annotated
from uuid import UUID

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient

from . import config
from .db import Database
from .graph import build_graph
from .llm import load_model, scenarios
from .rag import KnowledgeBase
from .redact import redact
from .tools import Tools
from .tracing import setup, tracer

log = logging.getLogger(__name__)


class NewIncident(BaseModel):
    request: str = Field(min_length=5, max_length=4000)


class Decision(BaseModel):
    approval_id: UUID
    approve: bool


class Feedback(BaseModel):
    helpful: bool


def current_role(request: Request, credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]) -> str:
    for role, token in request.app.state.tokens.items():
        if hmac.compare_digest(credentials.credentials.encode(), token.encode()):
            return role
    raise HTTPException(401, "Unknown token")


def operator_only(role: Annotated[str, Depends(current_role)]) -> str:
    if role != "operator":
        raise HTTPException(403, "Only an operator can approve or decline actions")
    return role


def create_app(db: Database, graph, tokens: dict[str, str]) -> FastAPI:
    app = FastAPI(title="OpsPilot AI")
    app.state.tokens = tokens

    def advance(incident_id: str, step) -> None:
        """Run the graph until it finishes or needs an approval."""
        thread = {"configurable": {"thread_id": incident_id}}
        try:
            with tracer.start_as_current_span("incident", attributes={"incident.id": incident_id}):
                graph.invoke(step, thread)
            db.set_status(incident_id, "awaiting_approval" if graph.get_state(thread).next else "done")
        except Exception:
            log.exception("incident %s failed", incident_id)
            db.set_status(incident_id, "failed")

    def load(incident_id: UUID) -> dict:
        incident = db.incident(str(incident_id))
        if incident is None:
            raise HTTPException(404, "No such incident")
        return incident

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/me")
    def me(role: Annotated[str, Depends(current_role)]):
        return {"role": role, "model": config.MODEL, "samples": [s["request"] for s in scenarios()]}

    @app.get("/incidents", dependencies=[Depends(current_role)])
    def list_incidents():
        return db.incidents()

    @app.post("/incidents", status_code=202)
    def create_incident(body: NewIncident, tasks: BackgroundTasks, role: Annotated[str, Depends(current_role)]):
        request = redact(body.request.strip())  # before it reaches storage, logs or a prompt
        incident_id = db.create_incident(request, role)
        tasks.add_task(advance, incident_id, {"incident_id": incident_id, "request": request, "errors": []})
        return {"id": incident_id}

    @app.get("/incidents/{incident_id}", dependencies=[Depends(current_role)])
    def get_incident(incident_id: UUID):
        incident = load(incident_id)
        state = graph.get_state({"configurable": {"thread_id": str(incident_id)}}).values
        return {
            **incident,
            "state": state,
            "approval": db.approval(str(incident_id)),
            "tool_calls": db.tool_calls(str(incident_id)),
            "feedback": db.feedback(str(incident_id)),
        }

    @app.post("/incidents/{incident_id}/decision", status_code=202)
    def decide(incident_id: UUID, body: Decision, tasks: BackgroundTasks, user: Annotated[str, Depends(operator_only)]):
        load(incident_id)
        if not db.decide(str(incident_id), str(body.approval_id), body.approve, user):
            raise HTTPException(409, "There is no pending approval with that ID")
        db.set_status(str(incident_id), "running")
        tasks.add_task(advance, str(incident_id), Command(resume=True))
        return {"status": "approved" if body.approve else "declined"}

    @app.put("/incidents/{incident_id}/feedback")
    def give_feedback(incident_id: UUID, body: Feedback, user: Annotated[str, Depends(current_role)]):
        if load(incident_id)["status"] != "done":
            raise HTTPException(409, "Feedback opens once the incident is done")
        db.set_feedback(str(incident_id), user, body.helpful)
        return {"helpful": body.helpful}

    return app


def main() -> FastAPI:
    tokens = {"viewer": os.environ["VIEWER_TOKEN"], "operator": os.environ["OPERATOR_TOKEN"]}
    if not all(tokens.values()) or tokens["viewer"] == tokens["operator"]:
        raise SystemExit("VIEWER_TOKEN and OPERATOR_TOKEN must both be set, and must differ")
    setup("opspilot-api")
    db = Database(config.DATABASE_URL)
    # shortcut: runs live in this process, so a restart fails them; move to a job queue before running replicas.
    db.fail_interrupted_runs()
    checkpointer = PostgresSaver(db.pool)
    checkpointer.setup()
    kb = KnowledgeBase(QdrantClient(url=config.QDRANT_URL))
    return create_app(db, build_graph(load_model(), kb, Tools(config.MCP_URL, db), db, checkpointer), tokens)
