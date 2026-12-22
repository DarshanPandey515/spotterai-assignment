FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./
COPY backend/pyproject.toml backend/pyproject.toml
COPY route_weather/pyproject.toml route_weather/pyproject.toml
COPY backend/src backend/src
COPY route_weather/src route_weather/src

RUN uv sync --frozen --all-packages --no-dev --no-editable --no-cache

COPY backend/gunicorn.conf.py backend/gunicorn.conf.py

RUN useradd --create-home --uid 10001 app

USER app

CMD ["gunicorn", "backend.config.wsgi:application", "--config", "backend/gunicorn.conf.py"]
