FROM ghcr.io/astral-sh/uv:0.11.32 AS uv

FROM python:3.11-slim

COPY --from=uv /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first, from the lockfile, so code changes keep this layer cached.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src/ ./src/
RUN uv sync --locked --no-dev --no-editable

# Bundled MCP servers run as stdio subprocesses of the app process (see
# mirador.mcp.client._default_server_configs) — they need their own source
# tree on disk. Not pip-installed: their sibling packages share flat
# module names (server.py, client.py, schemas.py), which would collide in
# a shared site-packages. Their extra runtime deps (numpy, pyyaml) are
# folded into this image's own dependencies above instead.
COPY mcp_servers/ ./mcp_servers/
COPY scripts/ ./scripts/
COPY db/ ./db/
ENV MCP_SERVERS_DIR=/app/mcp_servers

RUN useradd --create-home --uid 10001 app
USER app

EXPOSE 8000
CMD ["uvicorn", "mirador.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
