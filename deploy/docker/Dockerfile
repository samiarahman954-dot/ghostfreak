FROM mcr.microsoft.com/playwright/python:v1.47.0-jammy

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY config ./config
COPY alembic.ini ./alembic.ini

RUN pip install --no-cache-dir -e ".[redis]" \
 && playwright install chromium

ENV GT_API_PORT=8787 \
    DATABASE_URL=sqlite:////data/ghosttraffic.db \
    PYTHONUNBUFFERED=1

EXPOSE 8787

VOLUME ["/data"]

CMD ["ghosttraffic", "api"]
