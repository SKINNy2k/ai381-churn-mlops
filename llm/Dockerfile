FROM python:3.12.15-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG ENABLE_MLFLOW_TRACING=0
COPY requirements-tracing.txt .
RUN if [ "$ENABLE_MLFLOW_TRACING" = "1" ]; then pip install --no-cache-dir -r requirements-tracing.txt; fi
COPY __init__.py app.py guardrails.py metrics.py ollama_client.py rag.py tools.py tracing.py ./llm/
COPY knowledge/ ./llm/knowledge/
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
CMD ["python", "-m", "uvicorn", "llm.app:app", "--host", "0.0.0.0", "--port", "8080"]
