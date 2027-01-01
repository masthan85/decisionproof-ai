# Deployment

Local install, Docker Compose and PostgreSQL steps are in [SETUP.md](../SETUP.md). The API and its migrations were run against PostgreSQL 16; the Docker Compose file has not been run. The Compose ports are bound to 127.0.0.1 only, both images build from the repository root (`infrastructure/docker`), and the API container runs migrations on start as a non-root user.

## Hosting for judges (requires the author's approval and may cost money)

Any container host works: one container for the API with a managed PostgreSQL and a persistent volume for uploads, one for the web app with `NEXT_PUBLIC_API_URL` set at build time and `CORS_ORIGINS` set on the API to the web app's address. Put both behind HTTPS. Nothing has been deployed.

## Configuration

See `.env.example`. Optional: Future AGI keys, model provider and key, `MASK_TRACE_VALUES`, `SESSION_TTL_HOURS` (default 12), `UPLOAD_DIR`. Before hosting, set `DEMO_SIGN_IN` deliberately (`false` unless the demonstration is meant to be public) and `AUDIT_KEY` to a long random value.
