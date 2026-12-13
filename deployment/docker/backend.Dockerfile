# Multi-stage production-grade backend container
FROM python:3.10-slim as builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

ARG INSTALL_UPSTOX=false

COPY deployment/docker/requirements.docker.txt ./requirements.docker.txt
COPY backend/requirements-upstox.txt ./requirements-upstox.txt
RUN pip install --no-cache-dir --user -r requirements.docker.txt \
    && if [ "$INSTALL_UPSTOX" = "true" ]; then pip install --no-cache-dir --user -r requirements-upstox.txt; fi

FROM python:3.10-slim as runner

WORKDIR /app

RUN useradd -m -u 1001 appuser

COPY --from=builder /root/.local /home/appuser/.local
COPY --chown=appuser:appuser backend /app/backend
COPY --chown=appuser:appuser .env.example /app/.env.example

ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV APP_HOST=0.0.0.0
ENV APP_PORT=8000

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
