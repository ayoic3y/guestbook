# Stage 1: установка зависимостей в отдельную папку
FROM public.ecr.aws/docker/library/python:3.10-alpine AS builder
WORKDIR /app

COPY req.txt .
RUN pip install --no-cache-dir --prefix=/install -r req.txt

# Stage 2: чистый финальный образ
FROM public.ecr.aws/docker/library/python:3.10-alpine
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN adduser -D appuser

COPY --from=builder /install /usr/local
COPY app.py migrate.py ./
COPY migrations ./migrations

USER appuser
EXPOSE 5000

CMD ["sh", "-c", "python migrate.py && uvicorn app:app --host 0.0.0.0 --port 5000"]
