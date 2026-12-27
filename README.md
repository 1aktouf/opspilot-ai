# OpsPilot AI

A multi-agent copilot for common IT incidents. It searches runbooks, checks live service data through an MCP server, explains the likely cause with citations, and runs a fix only after an operator approves it.

All infrastructure is simulated, so the demo is safe to run anywhere.

## Run it

You need Docker.

```bash
docker compose up --build
```

Open http://localhost:8501 and sign in with `demo-operator`, or `demo-viewer` to see what someone without approval rights sees. Pick the staging latency incident and choose Investigate.

The default demo mode replays scripted model answers for the sample incidents, so it needs no API key. Search, tools, approvals and safety checks all run for real.

To use a live model on any question, copy `.env.example` to `.env`, set `OPSPILOT_MODEL=claude-opus-5-6` and `ANTHROPIC_API_KEY`, then start it again. Live mode sends the incident text, retrieved documents and tool results to the Claude API. That model requires 30-day data retention on your Anthropic account.

Restarting a service in the demo makes it healthy. Run `docker compose restart mcp` to break it again.

## How it works

```mermaid
flowchart LR
    UI[Streamlit UI] --> API[FastAPI]
    API --> T[Triage]
    subgraph LangGraph
        T --> K[Knowledge search]
        T --> D[Diagnostics]
        K --> R{Enough evidence?}
        D --> R
        R -- yes --> P[Planner]
        R -- no --> S[Reporter]
        P -- action --> A[/Operator approval/]
        P -- advice only --> S
        A -- approved --> E[Executor and check]
        A -- declined --> S
        E --> S
    end
    K --> Q[(Qdrant)]
    D --> M[MCP server]
    E --> M
    API --> PG[(PostgreSQL)]
    M --> PG
```

The graph is the supervisor. Routing and safety rules are ordinary code, so a model cannot talk its way past them.

| File | What it does |
| --- | --- |
| `opspilot/graph.py` | Agents, routing and the rules for offering an action |
| `opspilot/mcp_server.py` | The mock tools, which enforce approvals and the staging-only rule |
| `opspilot/tools.py` | MCP client with timeouts, one retry for reads, and the audit trail |
| `opspilot/rag.py` | Document chunking, indexing and search |
| `opspilot/db.py` | Incidents, approvals, tickets and audit records |
| `opspilot/llm.py` | Claude, or the scripted answers |
| `opspilot/api.py`, `opspilot/ui.py` | HTTP API and web page |
| `kb/`, `scenarios/` | Sample documents and incidents |

## Safety rules

- Every change needs an approval that an operator recorded through the API. The MCP server checks it again in the database.
- An approval works once, and only for the exact tool and arguments shown.
- Restarts work on staging services only.
- An action is offered only if a retrieved document supports its cause. Citations that don't match retrieved evidence are removed.
- Every tool call is recorded before it runs. Changes are never retried automatically.
- Common password, token and key formats are removed from requests before they are stored or sent to a model. This is pattern matching, so don't rely on it for real secrets.

The MCP server has no login. Compose keeps it on the private container network, so don't publish its port. Change both access tokens before letting anyone else reach the app.

## Develop

You need [uv](https://docs.astral.sh/uv/). The tests create and drop their own `opspilot_test` database.

```bash
docker compose up -d postgres
uv run pytest
```
