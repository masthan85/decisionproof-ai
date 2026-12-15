# Deployment

## Local without Docker (tested)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-local.txt
cd apps/api && ../../.venv/bin/alembic upgrade head && ../../.venv/bin/uvicorn app.api:app --port 8000
# in another terminal, from the repository root
npm ci && npm run build && npm start -w apps/web
```

SQLite is used unless `DATABASE_URL` is set. For PostgreSQL: `DATABASE_URL=postgresql+psycopg://user:password@host:5432/decisionproof`, then `alembic upgrade head` (tested on PostgreSQL 16).

## Docker Compose (written, not run in the build environment)

```bash
cp .env.example .env    # set POSTGRES_PASSWORD
docker compose up --build
```

Ports are bound to 127.0.0.1 only. Both images build from the repository root (`infrastructure/docker`). The API container runs migrations on start and runs as a non-root user.

## Hosting for judges (requires the author's approval and may cost money)

Any container host works: one container for the API with a managed PostgreSQL and a persistent volume for uploads, one for the web app with `NEXT_PUBLIC_API_URL` set at build time and `CORS_ORIGINS` set on the API to the web app's address. Put both behind HTTPS. Nothing has been deployed.

## Configuration

See `.env.example`. Optional: Future AGI keys, model provider and key, `MASK_TRACE_VALUES`, `SESSION_TTL_HOURS` (default 12), `UPLOAD_DIR`.
