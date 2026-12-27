"""MCP client. Every attempt is written to the audit trail before it runs."""

import asyncio

from mcp import Client

from . import config
from .db import Database

READ_ONLY = {"list_services", "get_service_health", "get_recent_deployments", "search_incident_tickets"}
WRITE = {"restart_staging_service", "create_incident_ticket"}


class ToolFailure(Exception):
    pass


class Tools:
    def __init__(self, server, db: Database):
        self.server = server  # a URL, or an in-process server in tests
        self.db = db

    def call(self, incident_id: str, agent: str, name: str, args: dict) -> dict:
        if name not in READ_ONLY | WRITE:
            raise ToolFailure(f"{name} is not an allowed tool")
        # A write that timed out may still have happened, so only reads are retried, and only once.
        for attempts_left in (1, 0) if name in READ_ONLY else (0,):
            call_id = self.db.start_tool_call(incident_id, agent, name, args)
            try:
                result = asyncio.run(asyncio.wait_for(self._send(name, args), config.TOOL_TIMEOUT_S))
            except Exception as e:  # the transport raises many types; all mean the call did not complete
                error, retry = f"{name} did not respond ({type(e).__name__})", True
            else:
                if not result.is_error:
                    self.db.finish_tool_call(call_id, "ok", result.structured_content)
                    return result.structured_content
                error, retry = " ".join(getattr(c, "text", "") for c in result.content), False
            self.db.finish_tool_call(call_id, "error", error)
            if not (retry and attempts_left):
                raise ToolFailure(error)

    async def _send(self, name: str, args: dict):
        async with Client(self.server) as client:
            return await client.call_tool(name, args)
