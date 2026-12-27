"""Knowledge base: ingest Markdown into Qdrant and search it with citable chunk IDs.

Run `python -m opspilot.rag` to (re)build the index from kb/.
"""

import logging
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

from . import config

log = logging.getLogger(__name__)
COLLECTION = "knowledge"
CHUNK_WORDS, OVERLAP_WORDS = 180, 40


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def chunk(path: Path) -> list[dict]:
    """Split one document by heading; long sections become overlapping windows."""
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in front.strip().splitlines())
    chunks = []
    for section in re.split(r"^## ", body, flags=re.M)[1:]:
        heading, _, text = section.partition("\n")
        words = text.split(" ")
        for n, start in enumerate(range(0, max(len(words) - OVERLAP_WORDS, 1), CHUNK_WORDS - OVERLAP_WORDS)):
            chunks.append({
                **meta,
                "id": f"{path.stem}#{slug(heading)}" + (f"-{n + 1}" if n else ""),
                "source": path.name,
                "heading": heading.strip(),
                "text": " ".join(words[start:start + CHUNK_WORDS]).strip(),
            })
    return chunks


class KnowledgeBase:
    def __init__(self, client: QdrantClient):
        self.client = client
        self.embedder = TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir=config.MODEL_CACHE)

    def ingest(self, folder: Path) -> int:
        chunks = [c for path in sorted(folder.glob("*.md")) for c in chunk(path)]
        vectors = list(self.embedder.passage_embed([f"{c['title']}: {c['heading']}\n{c['text']}" for c in chunks]))
        # Rebuilt from scratch so chunks of edited or deleted documents never linger.
        self.client.delete_collection(COLLECTION)
        self.client.create_collection(
            COLLECTION, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE)
        )
        self.client.upsert(COLLECTION, [
            models.PointStruct(id=str(uuid5(NAMESPACE_URL, c["id"])), vector=v.tolist(), payload=c)
            for c, v in zip(chunks, vectors)
        ])
        return len(chunks)

    def search(self, query: str, limit: int = 8) -> list[dict]:
        vector = next(iter(self.embedder.query_embed(query))).tolist()
        points = self.client.query_points(COLLECTION, vector, limit=limit).points
        hits = [{**p.payload, "score": round(p.score, 3)} for p in points if p.score >= config.MIN_RELEVANCE]
        if not hits:
            log.warning("retrieval miss: best score %.3f", points[0].score if points else 0)
        return hits


if __name__ == "__main__":
    count = KnowledgeBase(QdrantClient(url=config.QDRANT_URL)).ingest(config.ROOT / "kb")
    print(f"Indexed {count} chunks")
