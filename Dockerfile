# =============================================================================
# Stage 1: Builder - Install dependencies with uv
# =============================================================================
FROM python:3.13.12-slim-trixie AS builder

# Disable buffering to stdin/stdout
ENV PYTHONUNBUFFERED=1 \
    # Prevent Python from writing pyc files
    PYTHONDONTWRITEBYTECODE=1 \
    # UV environment variables
    UV_COMPILE_BYTECODE=1

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set working directory
WORKDIR /build

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install Python dependencies using uv (uses pre-built binary wheels, no compiler needed)
RUN uv sync --frozen --no-dev --no-install-project

# =============================================================================
# Stage 2: Runtime - Create minimal production image
# =============================================================================
FROM python:3.13.12-slim-trixie AS runtime

# Set the file maintainer
LABEL org.opencontainers.image.authors="mark@markciecior.com"

# Disable buffering to stdin/stdout
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # Directory in container for all project files
    DOCKYARD_SRVHOME=/srv \
    # Virtual environment from builder
    VIRTUAL_ENV=/build/.venv \
    PATH="/build/.venv/bin:/root/.local/bin:$PATH" \
    # Timezone (avoids needing tzdata package)
    TZ=America/Chicago

# Copy virtual environment from builder
COPY --from=builder /build/.venv /build/.venv

# Create application subdirectories
RUN mkdir -p $DOCKYARD_SRVHOME/static \
             $DOCKYARD_SRVHOME/logs

# Copy entrypoint script
COPY docker-entrypoint.sh /
RUN sed -i 's/\r//' /docker-entrypoint.sh && \
    chmod +x /docker-entrypoint.sh

# Copy application source code
COPY pyproject.toml uv.lock $DOCKYARD_SRVHOME/
COPY manage.py $DOCKYARD_SRVHOME/
COPY mysite $DOCKYARD_SRVHOME/mysite
COPY voting4h $DOCKYARD_SRVHOME/voting4h

# Set working directory
WORKDIR $DOCKYARD_SRVHOME

# Port to expose
EXPOSE 8000

# Entrypoint
ENTRYPOINT ["/docker-entrypoint.sh"]
