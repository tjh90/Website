# Multi-stage build of the website image. Build from the repository root:
#   docker build -f build/Dockerfile --target website-run .

FROM ghcr.io/astral-sh/uv:python3.15-trixie-slim@sha256:864fec3566dc96fed76c6cc5aeb3b7d4f508f857b9ab976f418afcc502baafcf AS website-builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

# Dependencies first, so this layer is cached until uv.lock changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project

COPY pyproject.toml uv.lock .python-version README.md LICENSE ./
COPY src ./src

# The drawing module is built by Maven before this image (README, "Build the drawing module").
COPY blackboard-pen/pom.xml ./blackboard-pen/
COPY blackboard-pen/src ./blackboard-pen/src
RUN compiled=src/website/static/blackboard-pen; \
    if ! test -f "$compiled/pen.js" || ! diff -r blackboard-pen "$compiled/source"; then \
        echo "The drawing module is missing or out of date. Run 'mvn package' in blackboard-pen/ first." >&2; \
        exit 1; \
    fi

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable


FROM python:3.15-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS website-run

# /data holds the Blackboard. A new volume mounted there takes on its owner.
RUN useradd --system --uid 10001 --no-create-home website \
    && install --directory --owner=website --group=website /data

COPY --from=website-builder --chown=website:website /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    WEBSITE_DATA_DIR=/data

# Source revision shown on the About page (AGPL §13); passed in by CI or compose.
ARG WEBSITE_REVISION=
ENV WEBSITE_REVISION=${WEBSITE_REVISION}

# The website user, by number so that the host can tell it isn't root.
USER 10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]

# Proxy headers are trusted from any address because the container is only reachable from the
# internal Compose network (via Caddy).
CMD ["uvicorn", "website.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
