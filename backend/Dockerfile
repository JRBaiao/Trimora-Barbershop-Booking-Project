# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Base: Python runtime and production dependencies
# ---------------------------------------------------------------------------
FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore

WORKDIR /app

RUN groupadd --system --gid 1000 trimora \
    && useradd --system --uid 1000 --gid trimora --home-dir /app --shell /usr/sbin/nologin trimora \
    && mkdir -p /data/media \
    && chown -R trimora:trimora /data

COPY requirements.txt .
RUN pip install -r requirements.txt

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
    CMD ["python", "/app/docker/healthcheck.py"]
ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]

# ---------------------------------------------------------------------------
# Development: test tools, Django's auto-reloading server
# ---------------------------------------------------------------------------
FROM base AS dev

COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt

COPY --chown=trimora:trimora . .
ENV DJANGO_MEDIA_ROOT=/data/media
USER trimora
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ---------------------------------------------------------------------------
# Production: Gunicorn, static files collected at build time
# ---------------------------------------------------------------------------
FROM base AS prod

COPY . .
# Settings need no secrets or database to collect static files.
RUN DJANGO_DEBUG=false DJANGO_SECRET_KEY=collectstatic-build-only \
    python manage.py collectstatic --noinput \
    && rm -rf /app/tests /app/pytest.ini /app/requirements-dev.txt

ENV DJANGO_MEDIA_ROOT=/data/media
USER trimora
CMD ["gunicorn", "config.wsgi:application", "--config", "/app/docker/gunicorn.conf.py"]
