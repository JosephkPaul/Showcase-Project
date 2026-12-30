FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY evidence ./evidence
# The small open model becomes part of the image, so a start needs no download.
ENV FASTEMBED_CACHE_PATH=/srv/model
RUN .venv/bin/python -c "from evidence.embed import question_embedder; question_embedder()"

FROM python:3.13-slim
WORKDIR /srv
COPY --from=build /srv/.venv ./.venv
COPY --from=build /srv/model ./model
COPY evidence ./evidence
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
ENV FASTEMBED_CACHE_PATH=/srv/model HF_HUB_OFFLINE=1
USER nobody
EXPOSE 8001
# Monitoring is off until someone sets the OTEL_ variables, as deploy/monitoring.yml does.
ENV OTEL_SDK_DISABLED=true
CMD ["opentelemetry-instrument", "uvicorn", "evidence.main:app", "--host", "0.0.0.0", "--port", "8001"]
