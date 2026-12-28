# Stage 1: установка зависимостей в отдельную папку
FROM public.ecr.aws/docker/library/python:3.10-alpine AS builder
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: чистый финальный образ
FROM public.ecr.aws/docker/library/python:3.10-alpine
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN adduser -D appuser

COPY --from=builder /install /usr/local
COPY app.py .

USER appuser
EXPOSE 5000

CMD ["python", "app.py"]
