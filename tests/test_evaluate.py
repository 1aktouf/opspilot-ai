import json

from opspilot.evaluate import QUESTIONS, Answer, report, score_answers, score_search
from opspilot.llm import ModelError
from opspilot.rag import chunk
from opspilot import config

ROWS = [
    {"question": "right", "sources": ["a#1"], "hits": [{"id": "a#1", "text": "x", "source": "a.md"}, {"id": "b#1", "text": "y", "source": "b.md"}], "passed": True, "first": True},
    {"question": "wrong", "sources": ["a#1"], "hits": [{"id": "b#1", "text": "y", "source": "b.md"}], "passed": False, "first": False},
    {"question": "silent", "sources": ["a#1"], "hits": [{"id": "a#1", "text": "x", "source": "a.md"}], "passed": True, "first": True},
    {"question": "broken", "sources": ["a#1"], "hits": [{"id": "a#1", "text": "x", "source": "a.md"}], "passed": True, "first": True},
    {"question": "not found", "sources": ["a#1"], "hits": [], "passed": False, "first": False},
]


class Model:
    def ask(self, stage, schema, task, data):
        cites = {"right": [["a#1"], ["b#1"], []], "wrong": [["a#1"]], "silent": []}
        if data["request"] == "broken":
            raise ModelError("down")
        return Answer(statements=[{"text": "t", "citations": c} for c in cites[data["request"]]])


def test_only_correct_retrieved_citations_count():
    # "wrong" cites the right section without having been shown it, which must not count.
    assert score_answers(Model(), ROWS) == {"backed": 1, "total": 4, "unanswered": 2, "failed": 1}
    assert "1 of 4 (25%)" in report(ROWS, score_answers(Model(), ROWS))


def test_question_list_is_valid():
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    sections = {c["id"] for path in (config.ROOT / "kb").glob("*.md") for c in chunk(path)}
    assert len({q["question"] for q in questions}) == 30
    assert {s for q in questions for s in q["sources"]} <= sections


def test_search_quality_does_not_slip(kb):
    rows = score_search(kb, json.loads(QUESTIONS.read_text(encoding="utf-8")))
    assert sum(r["passed"] for r in rows if r["sources"]) >= 23
    assert sum(r["first"] for r in rows) >= 21
    assert all(r["passed"] for r in rows if not r["sources"])
