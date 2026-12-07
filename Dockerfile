FROM python:3.12-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev && rm -rf /var/lib/apt/lists/*
COPY requirements/ /app/requirements/
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements/production.txt
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libmariadb3 && rm -rf /var/lib/apt/lists/* && groupadd -r vital && useradd -r -g vital vital
COPY --from=builder /wheels /wheels
COPY requirements/ /app/requirements/
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements/production.txt && rm -rf /wheels
COPY . /app
RUN mkdir -p /app/private_media /app/.run && chown -R vital:vital /app
USER vital
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2", "--timeout", "60", "--access-logfile", "/dev/null", "config.wsgi:application"]
