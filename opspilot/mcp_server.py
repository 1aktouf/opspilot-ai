"""Mock operations tools over MCP. Write tools re-check policy and approval here, whatever the caller claims."""

import copy
import json
import re
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from . import config
from .db import Database
from .tracing import setup

INFRASTRUCTURE = json.loads((Path(__file__).parent / "infrastructure.json").read_text(encoding="utf-8"))


class TicketPayload(BaseModel):
    service: str
    title: str = Field(min_length=3, max_length=200)
    severity: Literal["low", "medium", "high", "critical"]


def build_server(db: Database) -> MCPServer:
    mcp = MCPServer("opspilot-tools")
    services = copy.deepcopy(INFRASTRUCTURE["services"])  # restarts change this copy; restarting the server resets it

    def find(service: str) -> dict:
        if service not in services:
            raise ToolError(f"Unknown service {service!r}. Known services: {', '.join(services)}")
        return services[service]

    @mcp.tool()
    def list_services() -> dict[str, Any]:
        """List every service and the environment it runs in. Read-only."""
        return {"services": {name: s["environment"] for name, s in services.items()}}

    @mcp.tool()
    def get_service_health(service: str) -> dict[str, Any]:
        """Current health, latency, error rate and resource use for a service. Read-only."""
        return {"service": service, "environment": find(service)["environment"], **find(service)["health"]}

    @mcp.tool()
    def get_recent_deployments(service: str) -> dict[str, Any]:
        """Recent deployments of a service, newest first. Read-only."""
        return {"service": service, "deployments": find(service)["deployments"]}

    @mcp.tool()
    def search_incident_tickets(query: str) -> dict[str, Any]:
        """Past incident tickets that share the most words with the query. Read-only."""
        def words(text: str) -> set[str]:
            return set(re.findall(r"[a-z0-9]{3,}", text.lower()))
        scored = [(len(words(query) & words(f"{t['service']} {t['title']}")), t) for t in INFRASTRUCTURE["past_tickets"]]
        ranked = sorted((s for s in scored if s[0] >= 2), key=lambda s: -s[0])
        return {"tickets": [t for _, t in ranked[:3]]}

    @mcp.tool()
    def restart_staging_service(service: str, approval_id: str) -> dict[str, Any]:
        """Restart a staging service. Needs an unused approval for exactly this service."""
        target = find(service)
        if target["environment"] != "staging":
            raise ToolError(f"{service} is not a staging service, so it cannot be restarted here")
        if not db.use_approval(approval_id, "restart_staging_service", {"service": service}):
            raise ToolError("No valid approval for this action")
        target["health"] = target["after_restart"]
        return {"service": service, "result": "restarted"}

    @mcp.tool()
    def create_incident_ticket(payload: TicketPayload, approval_id: str) -> dict[str, Any]:
        """Create an incident ticket. The approval ID is the idempotency key: repeats return the same ticket."""
        find(payload.service)
        args = {"payload": payload.model_dump()}
        if db.use_approval(approval_id, "create_incident_ticket", args):
            ticket = db.create_ticket(approval_id, args["payload"])
        else:
            ticket = db.ticket(approval_id)
        if not ticket or ticket["payload"] != args["payload"]:
            raise ToolError("No valid approval for this action")
        return {"ticket": f"INC-{2000 + ticket['number']}", **ticket["payload"]}

    return mcp


if __name__ == "__main__":
    setup("opspilot-tools")
    # No login of its own: keep this port on a private network, as compose.yaml does.
    build_server(Database(config.DATABASE_URL)).run("streamable-http", host="0.0.0.0", port=8001)
