import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://opspilot:opspilot@localhost:5432/opspilot")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
MCP_URL = os.getenv("MCP_URL", "http://localhost:8001/mcp")
TRACES_URL = os.getenv("TRACES_URL")  # where the browser finds Jaeger; the link is hidden when unset
API_URL = os.getenv("API_URL", "http://localhost:8000")

# "scripted" replays scenarios/*.json and needs no API key; anything else is a Claude model ID.
MODEL = os.getenv("OPSPILOT_MODEL", "scripted")

MODEL_CACHE = os.getenv("EMBED_CACHE", str(ROOT / ".models"))
TOOL_TIMEOUT_S = 10
# A section counts as a match on either score. Both were calibrated on questions outside evals/questions.json.
MIN_RELEVANCE = 0.68  # vector similarity, bge-small-en-v1.5
MIN_RANK = -1.0  # ranking model, ms-marco-MiniLM-L-6-v2
