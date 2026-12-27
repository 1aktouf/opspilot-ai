FROM python:3.13-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 EMBED_CACHE=/models
# Search models, baked in so containers start without a download.
COPY opspilot/__init__.py opspilot/config.py opspilot/rag.py opspilot/
RUN python -c "from opspilot.rag import KnowledgeBase; KnowledgeBase(None)"
COPY . .
RUN useradd --system app && chown -R app /models
USER app
