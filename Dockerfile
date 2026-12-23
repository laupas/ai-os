# The web console (web/): React, built once here and served by ai-os as static files.
FROM node:26-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# stable-diffusion.cpp for drawing pictures inside ai-os (Settings → Images, local).
# Only a source package exists, so it is compiled here, without the compilers
# reaching the image. Not native to the build machine: the image runs elsewhere.
FROM python:3.14-slim AS diffusion
ARG TARGETARCH
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential cmake git \
 && rm -rf /var/lib/apt/lists/*
RUN if [ "$TARGETARCH" = "amd64" ] || [ -z "$TARGETARCH" ]; then \
      export CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON"; \
    else \
      export CMAKE_ARGS="-DGGML_NATIVE=OFF"; \
    fi \
 && pip wheel --no-deps --quiet --wheel-dir /wheels stable-diffusion-cpp-python==0.4.7

# Python built for WebAssembly (WASI), for `run_python`: scripts run inside
# wasmtime (`PythonSandbox`), never as a process. The same file serves every
# architecture. Its packages are pure Python, installed for it, not for ai-os.
FROM python:3.14-slim AS wasi-python
ARG WASI_PYTHON=3.15.3
ARG WASI_SDK=33
ARG WASI_PYTHON_SHA256=5c16423350e8ea3fc91d197ba17a3bff79e3ff17e4378c8e47f8f69be277ae09
ADD --checksum=sha256:${WASI_PYTHON_SHA256} \
    https://github.com/brettcannon/cpython-wasi-build/releases/download/v${WASI_PYTHON}/python-${WASI_PYTHON}-wasi_sdk-${WASI_SDK}.zip /tmp/python.zip
RUN python -c "import zipfile; zipfile.ZipFile('/tmp/python.zip').extractall('/opt/wasi-python')" \
 && pip install --quiet --no-deps --no-compile --target /opt/wasi-python/site \
      openpyxl==3.1.5 et-xmlfile==2.0.0 \
 && rm -rf /opt/wasi-python/site/*.dist-info/RECORD

FROM python:3.14-slim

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
 && apt-get install -y --no-install-recommends nodejs npm ca-certificates git openssh-client libgomp1 \
 && rm -rf /var/lib/apt/lists/* \
 # A network share (Azure Files on App Service) mounts /data as root, not as the
 # user below; git would then refuse every repository in it as "dubious ownership".
 && git config --system --add safe.directory '*'

COPY --from=ghcr.io/astral-sh/uv:0.7.8 /uv /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY aios ./aios
COPY builtin ./builtin
COPY .claude ./.claude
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

# After the last sync, which would remove it: it is not in uv.lock, since only a
# source package exists. ai-os runs without it (the local image option says so).
COPY --from=diffusion /wheels /tmp/wheels
RUN uv pip install --python /opt/venv/bin/python --no-deps /tmp/wheels/*.whl && rm -rf /tmp/wheels

COPY --from=wasi-python /opt/wasi-python /opt/wasi-python
# Fails the build when a script cannot run: the sandbox is only tested here.
RUN python -m aios.sandbox.smoke_test

# /config and /storages are where AIOS_CONFIG_DIR and AIOS_STORAGES_DIR point when
# they are mounted separately. /app/.claude itself (not what is in it) belongs to
# the user, so SkillsLink can point the link at a configuration repository that
# is not /data/config.
RUN useradd --create-home --uid 1000 aios \
 && mkdir /data /config /storages && chown aios:aios /data /config /storages \
 && chown aios:aios /app/.claude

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
