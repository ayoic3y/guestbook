<div align="center">

# 📖 DevOps Guestbook

**Контейнеризованное веб-приложение с разделенными Frontend и REST API, multi-stage сборкой, автоматическим CI/CD и HTTPS на VPS**

[![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-REST%20API-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Nginx](https://img.shields.io/badge/Nginx-Reverse%20Proxy-009639?style=for-the-badge&logo=nginx&logoColor=white)](https://nginx.org/)
[![Docker](https://img.shields.io/badge/Docker-Multi--Stage-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![GitHub Actions](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/features/actions)

</div>

> [!TIP]
> **🌐 Живое демо на VPS:** [**https://35.209.91.89**](https://35.209.91.89)
>
> Зайдите на страницу и оставьте сообщение — оно отправится в REST API без перезагрузки страницы, сохранится в PostgreSQL и сразу станет видно всем посетителям сервера.

---

## 🏗️ Архитектура

Весь трафик проходит через единую точку входа (**Nginx** с TLS-терминацией). Запросы к `/api/*` проксируются в Flask-бэкенд, а `/` — в отдельный контейнер со статикой. За счет работы на одном origin не требуется настройка CORS.

```mermaid
flowchart TD
    Client["🌐 Browser / Client"] -->|HTTP :80 → 301 Redirect| Nginx
    Client -->|HTTPS :443 TLS| Nginx

    subgraph VPS["VPS — Docker Compose"]
        Nginx["Nginx Reverse Proxy<br/>nginx:alpine · 64 MB"]
        Frontend["Frontend Static UI<br/>nginx-unprivileged · non-root · 64 MB"]
        Backend["Backend REST API<br/>Flask · multi-stage · non-root · 128 MB"]
        DB[("PostgreSQL 15<br/>alpine · volume pg_data")]

        Nginx -->|"/"| Frontend
        Nginx -->|"/api/*"| Backend
        Backend -->|"TCP :5432<br/>depends_on: healthy"| DB
    end
```
---

## 🧩 Сервисы и ресурсы

| Сервис | Образ | Назначение | Лимит RAM | Политика рестарта |
| :--- | :--- | :--- | :---: | :---: |
| **`nginx`** | `nginx:alpine` | TLS-терминация (Let's Encrypt), редирект `80 → 443`, роутинг `/` и `/api/` | `64 MB` | `unless-stopped` |
| **`frontend`** | `ghcr.io/ayoic3y/guestbook/frontend:latest` | Отдача статического UI (HTML/CSS/JS + Fetch API) | `64 MB` | `unless-stopped` |
| **`backend`** | `ghcr.io/ayoic3y/guestbook/backend:latest` | JSON REST API на Flask, взаимодействие с PostgreSQL | `128 MB` | `unless-stopped` |
| **`db`** | `postgres:15-alpine` | Хранение записей в постоянном томе `pg_data` + `pg_isready` healthcheck | — | `unless-stopped` |

---

## ✨ Ключевые особенности и DevOps-практики

### 🐳 Оптимизация и безопасность контейнеров
* **Multi-stage сборка (`backend/Dockerfile`):** зависимости Python устанавливаются на этапе `builder` в изолированный префикс (`--prefix=/install`), а в финальный образ `python:3.10-alpine` копируются только готовые библиотеки и `app.py` — без компиляторов и кэша сборки.
* **Запуск от `non-root` пользователя:** процесс бэкенда работает под непривилегированным пользователем `appuser` (принцип минимальных привилегий).
* **Зеркало базовых образов:** сборка идет от `public.ecr.aws/docker/library/*`, что исключает лимиты и сбои авторизации Docker Hub в CI.

### ⚙️ Надежность инфраструктуры
* **Healthcheck базы данных:** `backend` стартует строго после того, как PostgreSQL пройдет проверку `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}` (`condition: service_healthy`).
* **Лимиты памяти и автовосстановление:** ограничение `mem_limit` / `memswap_limit` защищает 1 GB VPS от OOM-зависаний, а `restart: unless-stopped` поднимает стек после перезагрузок сервера.
* **Zero-downtime перезагрузка Nginx:** директория `./nginx` монтируется в `/etc/nginx/conf.d` целиком, позволяя обновлять конфиг через `nginx -s reload` без проблем с inode и разрыва соединений.
* **Изоляция секретов:** креды базы передаются через `.env` и не попадают в репозиторий.

### 🛡️ Безопасность приложения
* **Защита от XSS:** на фронтенде пользовательский ввод рендерится исключительно через `textContent` (без `innerHTML`).
* **Защита от SQL-инъекций:** все запросы в `psycopg2` параметризованы.
* **Валидация входных данных:** пустые сообщения отклоняются бэкендом со статусом `400 Bad Request`.

---

## 🔌 REST API

| Метод | Эндпоинт | Описание | Коды ответа |
| :---: | :--- | :--- | :---: |
| `GET` | `/api/messages` | Получить список всех сообщений (сначала новые) | `200 OK` |
| `POST` | `/api/messages` | Добавить новую запись (`{"name": "...", "message": "..."}`) | `201 Created`, `400 Bad Request` |
| `GET` | `/api/health` | Проверка доступности бэкенда | `200 OK` |

**Пример запроса:**
```bash
curl -s [https://35.209.91.89/api/health](https://35.209.91.89/api/health)
# {"status":"OK"}
```

---

## 🚀 CI/CD пайплайн (GitHub Actions)

Каждый `git push` в ветку `main` автоматически запускает цепочку:

1. **Fail-Fast тесты (`pytest`):** до сборки образов проверяются `/api/health` и валидация пустых запросов.
2. **Сборка двух образов:** параллельная подготовка `backend:latest` (multi-stage) и `frontend:latest`.
3. **Публикация в GHCR:** пуш образов в GitHub Container Registry (`ghcr.io/ayoic3y/guestbook/*`).
4. **Автодеплой по SSH (`appleboy/ssh-action`):**
   * Включен `script_stop: true` — пайплайн мгновенно падает при любой ошибке на сервере.
   * Временный `docker login` с `GITHUB_TOKEN` → `docker compose pull` → `docker compose up -d --remove-orphans` → `docker logout` и очистка старых слоев (`docker image prune -f`).

---

## 📂 Структура проекта

```text
guestbook/
├── .github/
│   └── workflows/           # CI/CD: pytest → build (front + back) → GHCR → SSH deploy
├── backend/
│   ├── app.py               # Flask REST API + PostgreSQL
│   ├── test_app.py          # Автотесты pytest
│   ├── requirements.txt     # Зависимости (flask, psycopg2-binary, pytest)
│   └── Dockerfile           # Multi-stage сборка + non-root user
├── frontend/
│   ├── index.html           # Темный UI + Fetch API
│   └── Dockerfile           # Минимальный образ на nginx:alpine
├── docker-compose.yml       # Описание 4-контейнерного стека (референс конфига VPS)
└── nginx/
    └── default.conf         # Reverse proxy, SSL и маршрутизация /api/ и /
```

---

## 🧪 Локальный запуск тестов

```bash
cd backend
pip install -r requirements.txt
python -m pytest test_app.py
```
