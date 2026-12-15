# Infrastructure

- `docker/api.Dockerfile` and `docker/web.Dockerfile` build from the repository root, so the API image can install the engine and agent packages and include the synthetic demo documents.
- `../docker-compose.yml` runs PostgreSQL 16, the API and the web app, bound to 127.0.0.1.
- Database migrations live with the API in `apps/api/migrations` (Alembic) and run when the API container starts.

Status: the Compose stack has not been run in the build environment (no Docker daemon). The API and migrations were run against PostgreSQL 16 directly.
