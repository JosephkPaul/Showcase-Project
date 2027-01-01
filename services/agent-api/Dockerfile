FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
# The small open model becomes part of the image, so a start needs no download. It is always the
# same version. We ask for single files, because the store allows six times as many of these
# requests as questions about a whole model, and the library waits when it has to.
ENV EMBEDDING_MODEL_FOLDER=/srv/model HF_HUB_DISABLE_PROGRESS_BARS=1
RUN .venv/bin/python <<'END'
from huggingface_hub import hf_hub_download

model, version = "Snowflake/snowflake-arctic-embed-s", "e596f507467533e48a2e17c007f0e1dacc837b33"
words = ("config.json", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json")
for file in (*words, "onnx/model.onnx"):
    hf_hub_download(model, file, revision=version, local_dir="model")
END
RUN echo "579c1f1778a0993eb0d2a1403340ffb491c769247fb46acc4f5cf8ac5b89c1e1  model/onnx/model.onnx" | sha256sum --check
COPY app ./app
RUN .venv/bin/python -c "from app.meaning import embed; embed('test')"

FROM python:3.13-slim
# Holes in the operating system are repaired every day, but this image is built less often.
RUN apt-get update && apt-get upgrade --yes && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY --from=build /srv/.venv ./.venv
COPY --from=build /srv/model ./model
COPY app ./app
COPY investigate ./investigate
COPY recordings ./recordings
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
ENV EMBEDDING_MODEL_FOLDER=/srv/model HF_HUB_OFFLINE=1
USER nobody
EXPOSE 8000
# Monitoring is off until someone sets the OTEL_ variables, as deploy/monitoring.yml does.
# It looks for its sender even when it is off, and we install only the one for HTTP.
ENV OTEL_SDK_DISABLED=true OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
CMD ["opentelemetry-instrument", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
