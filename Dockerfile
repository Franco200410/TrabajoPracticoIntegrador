# Etapa de construccion: instala uv, las dependencias y el codigo
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Primero los archivos de dependencias: si solo cambia el codigo, Docker reutiliza esta capa
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Etapa final: solo el entorno y el codigo, sin uv ni herramientas de construccion
FROM python:3.13-slim AS runtime
RUN groupadd --system appgroup && useradd --system --gid appgroup appuser
WORKDIR /app
COPY --from=build --chown=appuser:appgroup /app .
ENV PATH="/app/.venv/bin:$PATH"

# La API no necesita ejecutarse como root
USER appuser
EXPOSE 8000
ENTRYPOINT ["fastapi", "run", "--host", "0.0.0.0", "--port", "8000"]
