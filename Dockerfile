FROM python:3.13-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Working directory
WORKDIR /app

# Copy dependency definitions
COPY pyproject.toml uv.lock README.md ./

# Copy source code
COPY src/ ./src/

ENV UV_CACHE_DIR=/tmp/uv-cache
ENV UV_NO_CACHE=1

# Install dependencies
RUN uv sync --frozen --no-dev

RUN ls -la /app && \
    ls -la /app/src && \
    ls -la /app/src/custom_genai_hub

ENV PATH="/app/.venv/bin:$PATH"

# Execute the Python module
ENTRYPOINT ["/app/.venv/bin/python", "-m", "custom_genai_hub.worker"]

