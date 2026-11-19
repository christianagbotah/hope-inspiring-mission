# Optional container deployment; production currently runs systemd.
# Match the tested Python 3.11 VPS runtime.
FROM python:3.11-slim-bookworm AS build
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/opt/venv/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev libjpeg62-turbo-dev zlib1g-dev libwebp-dev && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

FROM python:3.11-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/opt/venv/bin:$PATH" DJANGO_SETTINGS_MODULE=himsite.settings.production
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 libjpeg62-turbo zlib1g libwebp7 && rm -rf /var/lib/apt/lists/* && useradd --uid 10001 --create-home --shell /usr/sbin/nologin wagtail
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY --chown=wagtail:wagtail . /app
# Build static assets without production secrets.
RUN mkdir -p /app/media /app/static_collected && chown -R wagtail:wagtail /app/media /app/static_collected && DJANGO_SETTINGS_MODULE=himsite.settings.base python manage.py collectstatic --noinput --clear
USER wagtail
EXPOSE 8000
# Database migrations must be run separately at release time.
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz/', timeout=3)" || exit 1
CMD ["gunicorn", "himsite.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "2", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-"]
