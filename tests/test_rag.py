import pytest

from opspilot.rag import CHUNK_WORDS, chunk


@pytest.mark.parametrize("query, source", [
    ("api is slow", "runbook-api-latency.md"),
    ("users get 502 bad gateway", "runbook-502-errors.md"),
    ("certificate expired", "runbook-tls-certificates.md"),
    ("no space left on the build server", "runbook-disk-full.md"),
    ("saved changes not showing up straight away", "runbook-database-replication-lag.md"),
    ("jobs are piling up in the queue", "runbook-queue-backlog.md"),
    ("container keeps crashing on startup", "runbook-container-crashes.md"),
    ("getting 429 too many requests", "runbook-rate-limiting.md"),
    ("who do I escalate to if on-call does not answer", "policy-on-call.md"),
])
def test_finds_the_right_runbook(kb, query, source):
    assert kb.search(query)[0]["source"] == source


@pytest.mark.parametrize("query", [
    "book a meeting room", "office wifi is slow", "mobile app crashes on Android", "How do I rotate Kafka partitions?", "printer is jammed", "Jenkins licence renewal",
])
def test_unknown_topics_return_nothing(kb, query):
    assert kb.search(query) == []


def test_a_match_brings_the_rest_of_its_document(kb):
    found = {hit["id"] for hit in kb.search("Text messages not sending, provider errors and timeouts")}
    assert {f"runbook-third-party-outage#{part}" for part in ("symptoms", "diagnosis", "fix", "escalation")} == found


def test_long_sections_overlap(tmp_path):
    words = [f"w{n}" for n in range(400)]
    doc = tmp_path / "doc.md"
    doc.write_text("---\ntitle: T\n---\n## Big part\n" + " ".join(words))
    chunks = chunk(doc)
    assert [c["id"] for c in chunks] == ["doc#big-part", "doc#big-part-2", "doc#big-part-3"]
    assert chunks[0]["text"].split()[-40:] == chunks[1]["text"].split()[:40]
    assert chunks[-1]["text"].endswith("w399") and max(len(c["text"].split()) for c in chunks) <= CHUNK_WORDS
