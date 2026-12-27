"""Postgres: incidents, approvals, tickets and the audit trail."""

import json
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from .redact import redact

SCHEMA = """
CREATE TABLE IF NOT EXISTS incidents (
    id uuid PRIMARY KEY,
    request text NOT NULL,
    created_by text NOT NULL,
    status text NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'awaiting_approval', 'done', 'failed')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS approvals (
    id uuid PRIMARY KEY,
    incident_id uuid NOT NULL UNIQUE REFERENCES incidents,
    tool text NOT NULL,
    args jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'declined', 'used')),
    decided_by text,
    decided_at timestamptz
);
CREATE TABLE IF NOT EXISTS tickets (
    approval_id uuid PRIMARY KEY REFERENCES approvals,
    number bigint GENERATED ALWAYS AS IDENTITY,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS feedback (
    incident_id uuid NOT NULL REFERENCES incidents,
    given_by text NOT NULL,
    helpful boolean NOT NULL,
    given_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (incident_id, given_by)
);
CREATE TABLE IF NOT EXISTS tool_calls (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    incident_id uuid NOT NULL REFERENCES incidents,
    agent text NOT NULL,
    tool text NOT NULL,
    args jsonb NOT NULL,
    status text NOT NULL DEFAULT 'started',
    detail text,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
"""


class Database:
    def __init__(self, url: str):
        # autocommit and dict rows are what LangGraph's PostgresSaver needs from a shared pool.
        self.pool = ConnectionPool(
            url, open=True, kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0}
        )
        self.pool.wait()
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(7201)")  # API and MCP server start together
            conn.execute(SCHEMA, prepare=False)

    def _run(self, sql: str, *params) -> list[dict]:
        with self.pool.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else []

    def _one(self, sql: str, *params) -> dict | None:
        rows = self._run(sql, *params)
        return rows[0] if rows else None

    # incidents
    def create_incident(self, request: str, user: str) -> str:
        incident_id = str(uuid4())
        self._run("INSERT INTO incidents (id, request, created_by) VALUES (%s, %s, %s)", incident_id, request, user)
        return incident_id

    def set_status(self, incident_id: str, status: str) -> None:
        self._run("UPDATE incidents SET status = %s WHERE id = %s", status, incident_id)

    def fail_interrupted_runs(self) -> None:
        self._run("UPDATE incidents SET status = 'failed' WHERE status = 'running'")

    def incidents(self) -> list[dict]:
        return self._run("SELECT * FROM incidents ORDER BY created_at DESC LIMIT 50")

    def incident(self, incident_id: str) -> dict | None:
        return self._one("SELECT * FROM incidents WHERE id = %s", incident_id)

    # approvals
    def request_approval(self, incident_id: str, tool: str, args: dict) -> None:
        # DO NOTHING keeps a replayed graph node from replacing an approval someone already decided.
        self._run(
            "INSERT INTO approvals (id, incident_id, tool, args) VALUES (%s, %s, %s, %s)"
            " ON CONFLICT (incident_id) DO NOTHING",
            str(uuid4()), incident_id, tool, Jsonb(args),
        )

    def approval(self, incident_id: str) -> dict | None:
        return self._one("SELECT * FROM approvals WHERE incident_id = %s", incident_id)

    def decide(self, incident_id: str, approval_id: str, approve: bool, user: str) -> bool:
        """Record a decision once. False when there is nothing pending to decide."""
        return bool(self._run(
            "UPDATE approvals SET status = %s, decided_by = %s, decided_at = now()"
            " WHERE id = %s AND incident_id = %s AND status = 'pending'"
            " AND EXISTS (SELECT 1 FROM incidents i WHERE i.id = incident_id AND i.status = 'awaiting_approval')"
            " RETURNING id",
            "approved" if approve else "declined", user, approval_id, incident_id,
        ))

    def use_approval(self, approval_id: str, tool: str, args: dict) -> bool:
        """Spend an approval. It works once, and only for the exact tool and arguments that were approved."""
        return bool(self._run(
            "UPDATE approvals SET status = 'used'"
            " WHERE id = %s AND tool = %s AND args = %s AND status = 'approved' RETURNING id",
            approval_id, tool, Jsonb(args),
        ))

    # tickets
    def ticket(self, approval_id: str) -> dict | None:
        return self._one("SELECT number, payload FROM tickets WHERE approval_id = %s", approval_id)

    def create_ticket(self, approval_id: str, payload: dict) -> dict:
        self._run(
            "INSERT INTO tickets (approval_id, payload) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            approval_id, Jsonb(payload),
        )
        return self.ticket(approval_id)

    # feedback
    def set_feedback(self, incident_id: str, user: str, helpful: bool) -> None:
        self._run(
            "INSERT INTO feedback (incident_id, given_by, helpful) VALUES (%s, %s, %s)"
            " ON CONFLICT (incident_id, given_by) DO UPDATE SET helpful = excluded.helpful, given_at = now()",
            incident_id, user, helpful,
        )

    def feedback(self, incident_id: str) -> dict[str, bool]:
        rows = self._run("SELECT given_by, helpful FROM feedback WHERE incident_id = %s", incident_id)
        return {row["given_by"]: row["helpful"] for row in rows}

    # audit
    def start_tool_call(self, incident_id: str, agent: str, tool: str, args: dict) -> int:
        clean = {k: redact(v) if isinstance(v, str) else v for k, v in args.items()}
        return self._one(
            "INSERT INTO tool_calls (incident_id, agent, tool, args) VALUES (%s, %s, %s, %s) RETURNING id",
            incident_id, agent, tool, Jsonb(clean),
        )["id"]

    def finish_tool_call(self, call_id: int, status: str, detail) -> None:
        self._run(
            "UPDATE tool_calls SET status = %s, detail = %s, finished_at = now() WHERE id = %s",
            status, redact(json.dumps(detail))[:4000], call_id,
        )

    def tool_calls(self, incident_id: str) -> list[dict]:
        return self._run("SELECT * FROM tool_calls WHERE incident_id = %s ORDER BY id", incident_id)
