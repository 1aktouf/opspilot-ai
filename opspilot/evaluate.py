"""Score OpsPilot on evals/questions.json and print a Markdown report.

`python -m opspilot.evaluate` always scores search. With a live model set, it scores written answers too.
Questions with no sources are not covered by the documents, so the right result is to find or claim nothing.
"""

import json

from pydantic import BaseModel, Field
from qdrant_client import QdrantClient

from . import config
from .llm import ModelError, load_model
from .rag import KnowledgeBase

QUESTIONS = config.ROOT / "evals" / "questions.json"


class Statement(BaseModel):
    text: str
    citations: list[str] = Field(description="IDs, copied exactly from the evidence keys, that support this statement")


class Answer(BaseModel):
    statements: list[Statement] = Field(description="One fact each. Empty if the evidence does not answer the question")


def score_search(kb: KnowledgeBase, questions: list[dict]) -> list[dict]:
    rows = []
    for q in questions:
        hits = kb.search(q["question"])
        found = {h["id"] for h in hits}
        rows.append({
            **q, "hits": hits, "first": bool(hits) and hits[0]["id"] in q["sources"],
            "passed": bool(found & set(q["sources"])) if q["sources"] else not hits,
        })
    return rows


def score_answers(model, rows: list[dict]) -> dict:
    """A statement counts as backed only if it cites a section listed as a correct source for its question."""
    backed = total = unanswered = failed = 0
    for row in rows:
        if not row["hits"]:  # the app never asks the model without evidence, so neither does this
            unanswered += bool(row["sources"])
            continue
        try:
            answer = model.ask(
                "answer", Answer, "Answer the question using only the evidence. Cite every statement.",
                {"request": row["question"], "evidence": {h["id"]: h["text"] for h in row["hits"]}},
            )
        except ModelError:
            failed += 1
            continue
        retrieved = {h["id"] for h in row["hits"]}
        total += len(answer.statements)
        backed += sum(bool(set(s.citations) & retrieved & set(row["sources"])) for s in answer.statements)
        unanswered += bool(row["sources"]) and not answer.statements
    return {"backed": backed, "total": total, "unanswered": unanswered, "failed": failed}


def percent(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none"


def report(rows: list[dict], answers: dict | None) -> str:
    covered = [r for r in rows if r["sources"]]
    uncovered = [r for r in rows if not r["sources"]]
    lines = [
        "| Search | Result |", "| --- | --- |",
        f"| A correct section was found | {percent(sum(r['passed'] for r in covered), len(covered))} |",
        f"| A correct section was ranked first | {percent(sum(r['first'] for r in covered), len(covered))} |",
        f"| Nothing was returned for topics the documents don't cover | {percent(sum(r['passed'] for r in uncovered), len(uncovered))} |",
    ]
    if answers:
        lines += [
            "", f"| Written answers from {config.MODEL} | Result |", "| --- | --- |",
            f"| Statements backed by a correct source (target 90%) | {percent(answers['backed'], answers['total'])} |",
            f"| Covered questions left unanswered | {answers['unanswered']} |",
            f"| Questions that got no usable model reply | {answers['failed']} |",
        ]
    else:
        lines += ["", "Written answers were not scored, because no live model is set."]
    if misses := [r for r in rows if not r["passed"]]:
        lines += ["", "Search misses:", ""]
        for r in misses:
            got = ", ".join(dict.fromkeys(h["source"] for h in r["hits"])) or "nothing"
            lines.append(f"- {r['question']} Expected {' or '.join(r['sources']) or 'nothing'}; got {got}.")
    return "\n".join(lines)


if __name__ == "__main__":
    kb = KnowledgeBase(QdrantClient(":memory:"))
    kb.ingest(config.ROOT / "kb")
    results = score_search(kb, json.loads(QUESTIONS.read_text(encoding="utf-8")))
    print(report(results, None if config.MODEL == "scripted" else score_answers(load_model(), results)))
