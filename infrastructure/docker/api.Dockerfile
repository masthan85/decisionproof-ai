# Build from the repository root: docker build -f infrastructure/docker/api.Dockerfile .
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 10001 app
WORKDIR /srv
COPY apps/api/requirements.txt apps/api/requirements.txt
RUN pip install --no-cache-dir -r apps/api/requirements.txt
COPY packages packages
COPY agents agents
RUN for p in packages/evidence-engine packages/financial-engine packages/decision-engine \
      agents/requirements agents/extraction agents/verification agents/challenger agents/clarification; \
    do pip install --no-cache-dir --no-deps ./$p; done
COPY apps/api apps/api
COPY demo/suppliers demo/suppliers
COPY evaluations/results evaluations/results
RUN mkdir -p apps/api/data && chown -R app /srv
USER app
WORKDIR /srv/apps/api
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.api:app --host 0.0.0.0 --port 8000"]
