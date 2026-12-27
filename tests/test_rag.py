import pytest

from opspilot.rag import CHUNK_WORDS, chunk


@pytest.mark.parametrize("query, source", [
    ("api is slow", "runbook-api-latency.md"),
    ("users get 502 bad gateway", "runbook-502-errors.md"),
    ("certificate expired", "runbook-tls-certificates.md"),
    ("disk is full on the db node", "runbook-disk-full.md"),
])
def test_finds_the_right_runbook(kb, query, source):
    assert kb.search(query)[0]["source"] == source


@pytest.mark.parametrize("query", [
    "book a meeting room", "reset my email password", "kubernetes pod crash looping", "How do I rotate Kafka partitions?",
])
def test_unknown_topics_return_nothing(kb, query):
    assert kb.search(query) == []


def test_long_sections_overlap(tmp_path):
    words = [f"w{n}" for n in range(400)]
    doc = tmp_path / "doc.md"
    doc.write_text("---\ntitle: T\n---\n## Big part\n" + " ".join(words))
    chunks = chunk(doc)
    assert [c["id"] for c in chunks] == ["doc#big-part", "doc#big-part-2", "doc#big-part-3"]
    assert chunks[0]["text"].split()[-40:] == chunks[1]["text"].split()[:40]
    assert chunks[-1]["text"].endswith("w399") and max(len(c["text"].split()) for c in chunks) <= CHUNK_WORDS
