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

To see how long each agent took, open an incident and choose **See timings for each agent**. It opens Jaeger, which runs alongside the app at http://localhost:16686. An approved incident has two traces, one before the approval and one after.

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
| `opspilot/rag.py` | Document chunking, indexing, search and ranking |
| `opspilot/tracing.py` | OpenTelemetry setup |
| `opspilot/db.py` | Incidents, approvals, tickets, feedback and audit records |
| `opspilot/llm.py` | Claude, or the scripted answers |
| `opspilot/api.py`, `opspilot/ui.py` | HTTP API and web page |
| `kb/`, `scenarios/` | Sample documents and incidents |
| `opspilot/evaluate.py`, `evals/` | The evaluation and its questions |

## Safety rules

- Every change needs an approval that an operator recorded through the API. The MCP server checks it again in the database.
- An approval works once, and only for the exact tool and arguments shown.
- Restarts work on staging services only.
- An action is offered only if a retrieved document supports its cause. Citations that don't match retrieved evidence are removed.
- Every tool call is recorded before it runs. Changes are never retried automatically.
- Common password, token and key formats are removed from requests before they are stored or sent to a model. This is pattern matching, so don't rely on it for real secrets.

The MCP server has no login. Compose keeps it on the private container network, so don't publish its port. Change both access tokens before letting anyone else reach the app.

## Evaluation

`evals/questions.json` holds 30 questions: 25 that the documents answer, and 5 that they don't. Results for the current documents:

| Search | Result |
| --- | --- |
| A correct section was found | 24 of 25 (96%) |
| A correct section was ranked first | 22 of 25 (88%) |
| Nothing was returned for topics the documents don't cover | 5 of 5 (100%) |

The miss is "Someone saved a change but still sees the old value. Why?", which should find the replication lag runbook. It was left in because tuning search to this list would make the score meaningless.

"Found" means a correct section is anywhere in the results, which hold up to 12 sections. Without the ranking model, 19 of 25 were ranked first. The questions were written by the same author as the documents, so expect lower scores on real ones.

The project's target is that 90% of statements in written answers are backed by a correct source. **That has not been measured yet**, because it needs a live model. Run the evaluation with:

```bash
docker compose run --rm --no-deps api python -m opspilot.evaluate
```

With a live model set in `.env`, this also scores written answers, using about 30 paid model calls. It checks that each statement cites a correct section, not that the wording matches it, so read a sample yourself too.

## Develop

You need [uv](https://docs.astral.sh/uv/). The tests create and drop their own `opspilot_test` database.

```bash
docker compose up -d postgres
uv run pytest
```
