# Nexus AI — Production Deployment & Operations Guide

## 1. Docker Compose Production Stack

`docker-compose.yml` provisions 5 services with health checks and startup ordering:
1. `postgres` (`postgres:16-alpine`) — durable store for tenants, users, tokens, approvals, traces, evaluations, and LangGraph checkpoints.
2. `redis` (`redis:7-alpine`) — sliding-window rate limits and webhook deduplication cache.
3. `qdrant` (`qdrant/qdrant:v1.9.0`) — tenant-filtered dense vector index (`USE_IN_MEMORY_VECTOR=False` in Docker).
4. `backend` (`backend/Dockerfile`, non-root user `nexus`) — runs `alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4 --timeout-graceful-shutdown 30` with `/health` check.
5. `frontend` (`frontend/Dockerfile`, non-root user `nextjs`) — waits on `backend` healthy state (`condition: service_healthy`).

## 2. Database Migrations (`backend/alembic/`)

All tables and composite tenant indexes are managed by Alembic (`948546f02b14_initial_enterprise_schema.py`):
```bash
cd backend
alembic upgrade head
```

For clean ephemeral CI verification on SQLite:
```bash
DATABASE_URL="sqlite+aiosqlite:///./ci_migration_check.db" python -m alembic upgrade head
```

## 3. Required Production Environment Variables

| Variable | Description |
| --- | --- |
| `ENVIRONMENT` | Set to `production` to disable dev auto-seeding |
| `DATABASE_URL` | `postgresql+asyncpg://user:pass@host:5432/nexus_ai` |
| `SECRET_KEY` | 64-char random secret for HS256 JWT signing |
| `DATA_ENCRYPTION_KEY` | 64-char hex 32-byte key for AES-256-GCM secrets encryption |
| `REDIS_URL` | `redis://:password@host:6379/0` |
| `QDRANT_URL` | `http://qdrant:6333` |
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | e.g. `gemini` + `gemini-3.5-flash-lite` or `openai` + `gpt-4o-mini` |
| `USE_MOCK_LLM` / `USE_MOCK_SHOPIFY` | Must be `False` in live deployments |
| `SHOPIFY_API_KEY` / `SHOPIFY_API_SECRET` | Shopify App credentials |
| `CORS_ORIGINS` | Comma-separated allowed storefront & admin origins |
