# The web console (web/): React, built once here and served by ai-os as static files.
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.15-slim

LABEL org.opencontainers.image.source="https://github.com/laupas/ai-os" \
      org.opencontainers.image.description="ai-os v2: chat channels, senders and approvals around Claude agents"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    AIOS_DATA_DIR=/data \
    AIOS_REPO_DIR=/app \
    # Agent session transcripts live with the rest of the data, so a resumed
    # conversation survives the container being recreated.
    CLAUDE_CONFIG_DIR=/data/claude

# The Agent SDK wheel bundles Claude Code itself. Node.js is only for the external
# MCP servers in config.yaml, which start through `npx`; they can be slow to start
# the first time, hence the longer MCP timeout.
ENV MCP_TIMEOUT=120000
# The upgrade brings Debian's security fixes the base image does not have yet.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends nodejs npm ca-certificates git openssh-client \
 && rm -rf /var/lib/apt/lists/* \
 # A network share (Azure Files on App Service) mounts /data as root, not as the
 # user below; git would then refuse every repository in it as "dubious ownership".
 && git config --system --add safe.directory '*'

COPY --from=ghcr.io/astral-sh/uv:0.7.8 /uv /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY aios ./aios
COPY agents ./agents
COPY .claude ./.claude
COPY skills ./skills
COPY node ./node
COPY runner ./runner
COPY --from=web /web/dist ./aios/web/static
# The runner client, served to computers that join as runners (/hooks/runner/).
RUN uv build --wheel --quiet --out-dir /app/runner-dist /app/runner \
 && rm -rf /app/runner/dist
RUN uv sync --frozen --no-dev \
 # Files copied from the Google Drive mount are mode 0600; without this the
 # non-root user below cannot read its own code.
 && chmod -R a+rX /app \
 # The CLI reads skills only from .claude/skills: they are the configuration
 # repository's skills/, which the console changes and /app could not hold.
 && ln -s /data/config/skills /app/.claude/skills

RUN useradd --create-home --uid 1000 aios && mkdir /data && chown aios:aios /data

# The commit the console shows beside the version (BuildVersion), `-dirty` when
# the code built differs from it. Last, so a new commit rebuilds only this layer;
# the context has .git for this alone, nothing copies it into the image.
RUN --mount=type=bind,target=/src \
    c=$(git -C /src rev-parse --short=7 HEAD 2>/dev/null) \
 && { git -C /src diff --quiet HEAD -- aios agents skills node runner web pyproject.toml uv.lock Dockerfile \
      || c="$c-dirty"; } \
 && echo "$c" > aios/COMMIT || true
USER aios

CMD ["python", "-m", "aios"]
