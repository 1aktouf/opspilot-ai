import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.postgres import PostgresSaver
from qdrant_client import QdrantClient

from opspilot import config
from opspilot.api import create_app
from opspilot.db import Database
from opspilot.graph import build_graph
from opspilot.llm import ScriptedModel
from opspilot.mcp_server import build_server
from opspilot.rag import KnowledgeBase
from opspilot.tools import Tools

ADMIN_URL = os.getenv("TEST_POSTGRES_URL", config.DATABASE_URL)
TEST_DB = "opspilot_test"
VIEWER, OPERATOR = {"Authorization": "Bearer view"}, {"Authorization": "Bearer operate"}


@pytest.fixture(scope="session")
def db():
    """A throwaway database, so tests never touch demo data."""
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    database = Database(psycopg.conninfo.make_conninfo(ADMIN_URL, dbname=TEST_DB))
    yield database
    database.pool.close()


@pytest.fixture(scope="session")
def kb():
    base = KnowledgeBase(QdrantClient(":memory:"))
    base.ingest(config.ROOT / "kb")
    return base


@pytest.fixture
def server(db):
    return build_server(db)  # fresh mock infrastructure for each test


@pytest.fixture
def make_client(db, kb, server):
    checkpointer = PostgresSaver(db.pool)
    checkpointer.setup()

    def make(model=None, target=None):
        graph = build_graph(model or ScriptedModel(), kb, Tools(target or server, db), db, checkpointer)
        return TestClient(create_app(db, graph, {"viewer": "view", "operator": "operate"}))

    return make


@pytest.fixture
def client(make_client):
    return make_client()


def investigate(client, request):
    created = client.post("/incidents", json={"request": request}, headers=VIEWER)
    assert created.status_code == 202, created.text
    return fetch(client, created.json()["id"])


def fetch(client, incident_id):
    return client.get(f"/incidents/{incident_id}", headers=VIEWER).json()


def decide(client, incident, approve, headers=OPERATOR):
    body = {"approval_id": incident["approval"]["id"], "approve": approve}
    return client.post(f"/incidents/{incident['id']}/decision", json=body, headers=headers)


def tools_called(incident):
    return [c["tool"] for c in incident["tool_calls"]]
