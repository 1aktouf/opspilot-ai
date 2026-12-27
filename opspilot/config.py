import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://opspilot:opspilot@localhost:5432/opspilot")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
MCP_URL = os.getenv("MCP_URL", "http://localhost:8001/mcp")
API_URL = os.getenv("API_URL", "http://localhost:8000")

# "scripted" replays scenarios/*.json and needs no API key; anything else is a Claude model ID.
MODEL = os.getenv("OPSPILOT_MODEL", "scripted")

MODEL_CACHE = os.getenv("EMBED_CACHE", str(ROOT / ".models"))
TOOL_TIMEOUT_S = 10
MIN_RELEVANCE = 0.68  # calibrated in tests/test_rag.py against bge-small-en-v1.5
