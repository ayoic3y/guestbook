# 📖 Гостевая книга DevOps (Guestbook)

![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=flat&logo=postgresql&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-Alpine-009639?style=flat&logo=nginx&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=flat&logo=githubactions&logoColor=white)

Веб-приложение с общей лентой сообщений, развернутое на VPS в Docker Compose с автоматическим CI/CD-пайплайном, публикацией образов в GitHub Container Registry (GHCR) и HTTPS через Nginx.

> **🌐 Демо (развернуто на VPS):** [**https://35.209.91.89**](https://35.209.91.89)
>
> Можно зайти прямо сейчас и оставить запись — сообщение сразу сохранится в PostgreSQL и появится у всех посетителей сервера.

---

## ✨ Особенности проекта

* **Полный цикл CI/CD:** при каждом `git push` в ветку `main` автоматически запускаются автотесты `pytest`, собирается Docker-образ, пушится в `ghcr.io` и выкатывается на VPS по SSH без ручного вмешательства.
* **Безопасность веб-приложения:**
  * Защита от XSS за счет автоматического экранирования шаблонов Jinja2 (`render_template_string`).
  * Паттерн **PRG (Post/Redirect/Get)** — данные формы не светятся в URL, а обновление страницы (`F5`) не дублирует записи в БД.
  * Параметризованные SQL-запросы в `psycopg2` для защиты от SQL-инъекций.
* **HTTPS и Reverse Proxy:** Nginx принимает трафик на портах `80`/`443`, автоматически редиректит HTTP на HTTPS и работает с TLS-сертификатами Let's Encrypt.
* **Изолированная инфраструктура:** все сервисы (`nginx`, `web`, `db`) общаются внутри выделенной Docker-сети `prod_net`, порт базы данных не проброшен наружу, а данные PostgreSQL хранятся в постоянном volume (`pg_data`).
* **Легкий контейнер:** образ на базе `python:3.10-alpine` без лишних компиляторов и зависимостей сборки.
* **Healthcheck-эндпоинт:** маршрут `/health` возвращает `200 OK` для автотестов и проверки доступности сервиса.

---

## 🏗️ Архитектура

```text
Пользователь (Browser)
        │ HTTPS (443) / HTTP -> 301 Redirect (80)
        ▼
┌───────────────────┐
│   Nginx (Alpine)  │  ← TLS-терминация (Let's Encrypt)
└─────────┬─────────┘
          │ http://web:5000 (Docker-сеть prod_net)
          ▼
┌───────────────────┐
│  Flask App (web)  │  ← Образ из ghcr.io/ayoic3y/guestbook/guestbook:latest
└─────────┬─────────┘
          │ TCP 5432
          ▼
┌───────────────────┐
│ PostgreSQL 15 (db)│  ← Постоянный том pg_data
└───────────────────┘
```

---

## 📂 Структура проекта

Инфраструктурные конфиги (`docker-compose.yml`, настройки Nginx и сертификаты) хранятся непосредственно на сервере, а репозиторий отвечает за код приложения, тесты и сборку образа:

```text
guestbook/
├── .github/
│   └── workflows/       # Пайплайн GitHub Actions (тесты → сборка → GHCR → SSH-деплой)
├── app.py               # Flask-приложение, логика работы с PostgreSQL и встроенный UI
├── test_app.py          # Тесты pytest (проверка /health)
├── requirements.txt     # Python-зависимости (flask, psycopg2-binary, pytest)
└── Dockerfile           # Сборка минимального Alpine-образа
```

**На VPS (`~/guestbook/`):**
* `docker-compose.yml` — оркестрация сервисов `web`, `db`, `nginx`, тома `pg_data` и сети `prod_net`.
* `nginx/default.conf` — конфигурация reverse proxy, редиректа на HTTPS и пути для продления сертификатов Certbot.

---

## ⚙️ Как работает CI/CD

1. **Checkout & Setup** — загрузка кода и настройка Python 3.10.
2. **Test** — установка зависимостей и прогон `pytest test_app.py`. Если тесты падают, деплой останавливается.
3. **Build & Push** — сборка образа и публикация тега `latest` в `ghcr.io/ayoic3y/guestbook/guestbook`.
4. **Deploy** — подключение к VPS по SSH (`appleboy/ssh-action` с `script_stop: true`), скачивание свежего образа (`docker compose pull`) и обновление контейнера (`docker compose up -d`).

---

## 🧪 Локальный запуск тестов

```bash
pip install -r requirements.txt
pytest test_app.py
```
