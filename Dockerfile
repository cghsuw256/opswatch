FROM python:3.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OPSWATCH_DB=/data/db.sqlite3 \
    OPSWATCH_NATIVE_SHELL=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends iputils-ping sqlite3 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 opswatch \
    && useradd --uid 10001 --gid opswatch --create-home opswatch \
    && mkdir -p /app /data /opt/opswatch/data \
    && chown opswatch:opswatch /data

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY . .
COPY opt/opswatch/data/unit_members.csv /opt/opswatch/data/unit_members.csv

USER opswatch
EXPOSE 8000 8001
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=6 \
    CMD ["python", "docker/healthcheck.py"]
CMD ["python", "manage.py", "runserver", "--bind", "0.0.0.0"]
