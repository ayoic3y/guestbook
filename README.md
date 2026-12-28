<div align="center">

# 📖 DevOps Guestbook

**Контейнеризованное веб-приложение с разделенными Frontend и REST API, multi-stage сборкой, non-root контейнерами, контролем ресурсов (cgroups) и автоматическим CI/CD на VPS**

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

Весь трафик проходит через единую точку входа (**Nginx** с TLS-терминацией). Браузер сначала загружает статический UI (`GET /`) из контейнера `frontend`, после чего JavaScript на стороне клиента отправляет запросы `fetch('/api/*')` снова через **Nginx** в контейнер `backend`. Контейнеры `frontend` и `backend` изолированы друг от друга, а за счет работы на одном origin не требуется настройка CORS.

```mermaid
flowchart TD
    Client["🌐 Browser / Client<br/>(выполняет HTML + JS)"]
    Client -->|"HTTP :80 → 301 Redirect"| Nginx
    Client -->|"1. HTTPS :443 GET / (HTML/JS)"| Nginx
    Client -->|"2. HTTPS :443 fetch /api/* (JSON)"| Nginx

    subgraph VPS["VPS — Docker Compose"]
        Nginx["Nginx Reverse Proxy<br/>nginx:alpine · 64 MB"]
        Frontend["Frontend Static UI<br/>nginx-unprivileged · non-root :8080 · 64 MB"]
        Backend["Backend REST API<br/>Flask · multi-stage · non-root · 128 MB"]
        DB[("PostgreSQL 15<br/>alpine · 384 MB RAM / 512 MB swap · pg_data")]

        Nginx -->|"/"| Frontend
        Nginx -->|"/api/*"| Backend
        Backend -->|"TCP :5432<br/>depends_on: healthy"| DB
    end
```

---

## 🧩 Сервисы и лимиты ресурсов (cgroups)

Стек рассчитан на стабильную работу на VPS с **1 GB RAM**: для всех контейнеров заданы cgroup-ограничения памяти и политика автоперезапуска.

| Сервис | Образ | Назначение | Лимит RAM / Swap | Политика рестарта |
| :--- | :--- | :--- | :---: | :---: |
| **`nginx`** | `nginx:alpine` | TLS-терминация (Let's Encrypt), редирект `80 → 443`, роутинг `/` и `/api/` | `64 MB` / `0 MB` | `unless-stopped` |
| **`frontend`** | `ghcr.io/ayoic3y/guestbook/frontend:latest` | Отдача статического UI (`nginx-unprivileged`, порт `8080`, `non-root`) | `64 MB` / `0 MB` | `unless-stopped` |
| **`backend`** | `ghcr.io/ayoic3y/guestbook/backend:latest` | JSON REST API на Flask (multi-stage, `non-root`) | `128 MB` / `0 MB` | `unless-stopped` |
| **`db`** | `postgres:15-alpine` | Хранение записей в томе `pg_data`, healthcheck + тюнинг памяти | `384 MB` / `128 MB`* | `unless-stopped` |

*\*В `docker-compose.yml` задано `mem_limit: 384m` и `memswap_limit: 512m` (сумма RAM + Swap), чтобы при разовом пике нагрузки база не получила мгновенный `SIGKILL`.*

---

## ✨ Ключевые особенности и DevOps-практики

### 🐳 Оптимизация и безопасность контейнеров
* **Multi-stage сборка (`backend/Dockerfile`):** зависимости Python собираются на этапе `builder` (`--prefix=/install`), а в финальный образ `python:3.10-alpine` попадают только готовые пакеты и `app.py` — без компиляторов и кэша сборки.
* **Полный `non-root` для приложения:** `backend` работает под непривилегированным пользователем `appuser`, а `frontend` собран на официальном `ghcr.io/nginx/nginx-unprivileged:alpine` (UID `101`, порт `8080`), где даже master-процесс Nginx запускается не от `root`.
* **Независимость от лимитов Docker Hub:** базовые образы берутся из зеркал `public.ecr.aws` и `ghcr.io`.

### ⚙️ Надежность инфраструктуры
* **Двухуровневый контроль памяти БД:** на уровне самого PostgreSQL заданы параметры `shared_buffers=64MB`, `max_connections=30`, `work_mem=4MB`, а сверху стоит cgroup-предохранитель (`mem_limit: 384m`, `memswap_limit: 512m`), защищающий ОС и SSH от OOM.
* **Healthcheck базы данных:** `backend` стартует только после прохождения проверки `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}` (`condition: service_healthy`).
* **Zero-downtime перезагрузка Nginx:** директория `./nginx` монтируется в `/etc/nginx/conf.d` целиком; при деплое выполняется `nginx -t` и мягкий `nginx -s reload` без обрыва соединений.
* **Изоляция секретов:** реальные креды хранятся только в `.env` на сервере (добавлен в `.gitignore`), в репозитории лежит шаблон `.env.example`.

### 🛡️ Безопасность приложения
* **Защита от XSS:** пользовательский ввод на фронтенде рендерится исключительно через `textContent` (без `innerHTML`).
* **Защита от SQL-инъекций:** все SQL-запросы в `psycopg2` параметризованы.
* **Валидация входных данных:** пустые сообщения отклоняются бэкендом со статусом `400 Bad Request`.

---

## 🔌 REST API

| Метод | Эндпоинт | Описание | Коды ответа |
| :---: | :--- | :--- | :---: |
| `GET` | `/api/messages` | Получить список всех сообщений (сначала новые) | `200 OK` |
| `POST` | `/api/messages` | Добавить новую запись (`{"name": "...", "message": "..."}`) | `201 Created`, `400 Bad Request` |
| `GET` | `/api/health` | Проверка доступности бэкенда | `200 OK` |

```bash
curl -s [https://35.209.91.89/api/health](https://35.209.91.89/api/health)
# {"status":"OK"}
```

---

## 🚀 CI/CD пайплайн (GitHub Actions)

Каждый `git push` в ветку `main` автоматически запускает цепочку:

1. **Fail-Fast тесты (`pytest`):** до сборки образов проверяются `/api/health` и валидация пустых запросов.
2. **Сборка двух образов:** подготовка `backend:latest` (multi-stage) и `frontend:latest`.
3. **Публикация в GHCR:** авторизация через `GITHUB_TOKEN` и пуш публичных образов в `ghcr.io/ayoic3y/guestbook/*`.
4. **Доставка конфигов (Push-based IaC):** копирование актуальных `docker-compose.yml` и `nginx/default.conf` на VPS по `SCP`.
5. **Автодеплой по SSH (`script_stop: true`):** `docker compose pull` (без логина — пакеты публичные) → `docker compose up -d --remove-orphans` → `docker compose exec -T nginx nginx -t && nginx -s reload` → очистка неиспользуемых образов (`docker image prune -f`).

---

## 💻 Локальный запуск

Продакшен-файл `docker-compose.yml` настроен под HTTPS-сертификаты Let's Encrypt на VPS. Для запуска на локальной машине без SSL используется `docker-compose.local.yml` (собирает образы из локального кода и поднимает Nginx по HTTP).

### Требования
* Docker и Docker Compose v2

### Шаги запуска

1. **Клонируйте репозиторий:**
   ```bash
   git clone [https://github.com/ayoic3y/guestbook.git](https://github.com/ayoic3y/guestbook.git)
   cd guestbook
   ```

2. **Создайте файл `.env` из шаблона:**
   ```bash
   cp .env.example .env
   ```
   *(При желании замените пароль `POSTGRES_PASSWORD` внутри `.env`.)*

3. **Соберите и запустите стек:**
   ```bash
   docker compose -f docker-compose.local.yml up -d --build
   ```

4. **Откройте приложение в браузере:**
   * Веб-интерфейс: **http://localhost:8080**
   * Проверка API: `curl http://localhost:8080/api/health`

5. **Остановка и очистка:**
   ```bash
   docker compose -f docker-compose.local.yml down        # остановить контейнеры (данные БД сохранятся)
   docker compose -f docker-compose.local.yml down -v     # остановить и удалить том БД
   ```

### Запуск unit-тестов локально

```bash
cd backend
pip install -r requirements.txt
python -m pytest test_app.py
```

---

## 📂 Структура проекта

```text
guestbook/
├── .github/
│   └── workflows/               # CI/CD: pytest → build → GHCR → SCP → SSH deploy
├── backend/
│   ├── app.py                   # Flask REST API + PostgreSQL
│   ├── test_app.py              # Автотесты pytest
│   ├── requirements.txt         # Зависимости Python
│   └── Dockerfile               # Multi-stage сборка + non-root user (appuser)
├── frontend/
│   ├── index.html               # UI + Fetch API
│   └── Dockerfile               # nginx-unprivileged:alpine (non-root, порт 8080)
├── nginx/
│   ├── default.conf             # Продакшен-конфиг (HTTPS, Let's Encrypt, роутинг)
│   └── local.conf               # Локальный конфиг (HTTP без SSL)
├── .env.example                 # Шаблон переменных окружения
├── docker-compose.yml           # Продакшен-стек для VPS (4 контейнера, cgroups, HTTPS)
└── docker-compose.local.yml     # Стек для локального запуска и разработки (HTTP :8080)
```
