from conftest import decide, investigate
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from opspilot.llm import scenarios


def test_each_agent_and_tool_call_is_traced(client):
    exporter, provider = InMemorySpanExporter(), TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    incident = investigate(client, scenarios()[0]["request"])
    decide(client, incident, True)

    spans = {s.context.span_id: s for s in exporter.get_finished_spans()}
    runs = [s for s in spans.values() if s.name == "incident"]
    assert len(runs) == 2 and {s.attributes["incident.id"] for s in runs} == {incident["id"]}

    def ancestors(span):
        while span and span.parent:
            span = spans.get(span.parent.span_id)
            if span:
                yield span.name

    agents = {s.name for s in spans.values() if "incident" in ancestors(s)}
    assert {"triage", "knowledge", "diagnostics", "planner", "executor", "verify", "reporter"} <= agents
    restart = [s for s in spans.values() if "restart_staging_service" in s.name]
    assert restart and all("executor" in ancestors(s) for s in restart)
    assert not [s for s in spans.values() if not s.status.is_ok and not s.status.is_unset]
