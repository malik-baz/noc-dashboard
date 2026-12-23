FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN groupadd --gid 10001 noc && useradd --uid 10001 --gid noc --no-create-home noc
COPY pyproject.toml alembic.ini ./
COPY app ./app
COPY migrations ./migrations

FROM base AS test
ENV RUFF_CACHE_DIR=/tmp/ruff
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests ./tests
RUN mkdir -p /tmp/pytest && chown noc:noc /tmp/pytest
USER noc
CMD ["pytest", "-q"]

FROM base AS runtime
USER noc
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
