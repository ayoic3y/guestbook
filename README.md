# Guestbook — Production-Ready Web App & Observability Stack

**Live Demo:** https://35.209.91.89

Контейнеризированное веб-приложение гостевой книги (Flask + PostgreSQL + Nginx) с полным стеком наблюдаемости (Prometheus, Node Exporter, Grafana, Loki, Promtail), автоматическим CI/CD через GitHub Actions и жёсткой изоляцией прав (`non-root`) и ресурсов для работы на VPS с 1 ГБ RAM.

---

## Архитектура

```mermaid
flowchart TB
    Internet((Internet)) -->|HTTPS 443 / HTTP 80| Nginx["Nginx Proxy<br/>(non-root, :8080/:8443)"]
    Admin((Admin)) -->|SSH Tunnel<br/>127.0.0.1:3000 / :9090| Grafana["Grafana<br/>(:3000)"]

    subgraph DockerNetwork ["Internal Docker Network"]
        subgraph AppStack ["Application Stack"]
            Nginx -->|"/"| Frontend["Frontend<br/>(nginx-unprivileged, :8080)"]
            Nginx -->|"/api/"| Backend["Backend<br/>(Flask, multi-stage, :5000)"]
            Backend -->|SQL| DB[("PostgreSQL 15<br/>(:5432)")]
        end

        subgraph Observability ["Observability Stack (Isolated)"]
            Prometheus["Prometheus<br/>(:9090)"] -->|scrape /metrics| Backend
            Prometheus -->|scrape :9100| NodeExporter["Node Exporter<br/>(:9100)"]
            Promtail["Promtail<br/>(non-root + DOCKER_GID)"] -->|push backend logs| Loki["Loki<br/>(:3100, 48h retention)"]
            Grafana -->|PromQL| Prometheus
            Grafana -->|LogQL| Loki
        end
    end

    HostFS["Host OS<br/>(/proc, /sys, / :ro)"] -.-> NodeExporter
    DockerSock["/var/run/docker.sock :ro"] -.->|only backend container| Promtail
```

### Приложение
* **Nginx (`nginx`)** — reverse proxy, терминирует HTTPS (Let's Encrypt) на продакшене и маршрутизирует `/` на `frontend`, а `/api/` на `backend`.
* **Frontend (`frontend`)** — статический интерфейс на `ghcr.io/nginx/nginx-unprivileged:alpine`.
* **Backend (`backend`)** — REST API на Python (Flask) с экспортом метрик через `prometheus-flask-exporter`. Собран через multi-stage `Dockerfile`.
* **PostgreSQL (`db`)** — `postgres:15-alpine` с постоянным хранилищем (`pg_data`) и healthcheck.

### Наблюдаемость (Metrics & Logs)
* **Prometheus (`prometheus`)** — собирает метрики хоста (`node-exporter:9100`) и приложения (`backend:5000/metrics`).
* **Node Exporter (`node-exporter`)** — экспортирует метрики CPU, RAM, swap, диска и сети хоста (монтирует `/proc`, `/sys`, `/` строго в режиме `:ro`).
* **Loki (`loki`)** — легковесное хранилище логов с включённым компактором и автоматическим удалением логов старше **48 часов** (`retention_enabled: true`, `retention_period: 48h`).
* **Promtail (`promtail`)** — агент сбора логов, настроенный через фильтрацию Docker labels на чтение `stdout`/`stderr` **только контейнера `backend`**.
* **Grafana (`grafana`)** — визуализация метрик (дашборд `Node Exporter Full` ID `1860` + кастомный дашборд Flask API) и поиск по логам через LogQL в разделе **Explore**.

---

## Безопасность и Non-Root

Все 9 контейнеров стека работают без постоянных прав `root` в рабочих процессах:

| Сервис | Образ / сборка | Пользователь в контейнере | Примечания по безопасности |
| :--- | :--- | :--- | :--- |
| **`nginx`** | `ghcr.io/nginx/nginx-unprivileged:alpine` | `nginx` (`UID 101`) | Слушает `8080`/`8443` внутри контейнера; доступ к TLS-ключам выдан точечно через ACL для UID `101`. |
| **`frontend`** | `ghcr.io/nginx/nginx-unprivileged:alpine` | `nginx` (`UID 101`) | Отдаёт только статику на внутреннем порту `8080`. |
| **`backend`** | Multi-stage `Dockerfile` | `non-root` пользователь | Минимальный финальный образ без сборочных инструментов. |
| **`db`** | `postgres:15-alpine` | `postgres` (`non-root`) | Официальный entrypoint сбрасывает права на `postgres` сразу после инициализации тома. |
| **`prometheus`** | `prom/prometheus` | `nobody` (`UID 65534`) | Привязан только к `127.0.0.1` на хосте. |
| **`node-exporter`** | `prom/node-exporter` | `nobody` (`UID 65534`) | Монтирование файловых систем хоста только `:ro`, без проброса портов наружу. |
| **`grafana`** | `grafana/grafana` | `grafana` (`UID 472`) | Привязана только к `127.0.0.1`, доступ через SSH-туннель. |
| **`loki`** | `grafana/loki:3.2.0` | `loki` (`UID 10001`) | Порты на хост не проброшены; доступна только Grafana внутри Docker-сети (`http://loki:3100`). |
| **`promtail`** | `grafana/promtail:3.2.0` | `nobody` (`UID 65534`) + `DOCKER_GID` | `cap_drop: [ALL]`, `no-new-privileges:true`. *Примечание: монтирование `/var/run/docker.sock:ro` даёт доступ к Docker API; в enterprise-среде закрывается через `docker-socket-proxy`.* |

### Сетевая модель и управление ресурсами (Production)
* **Минимальная поверхность атаки:** наружу открыты только порты `22` (SSH по ключам), `80` и `443`. Внутренние сервисы (`Grafana`, `Prometheus`) доступны строго через SSH local port forwarding (`ssh -L 3000:127.0.0.1:3000 ...`), а `Loki`, `Promtail`, `Node Exporter`, `db` и `backend` вообще не имеют проброса портов на хост.
* **Защита от OOM хоста:** для всех контейнеров заданы жёсткие лимиты cgroups (`mem_limit` и `memswap_limit`), подобранные под VPS с 1 ГБ RAM.

---

## Локальный запуск (с полным мониторингом)

### 1. Клонирование и настройка `.env`
```bash
git clone [https://github.com/ayoic3y/guestbook.git](https://github.com/ayoic3y/guestbook.git)
cd guestbook
cp .env.example .env
```

Узнай GID группы `docker` на своей машине и впиши его в `.env` (переменная `DOCKER_GID`), чтобы `non-root` Promtail смог читать логи контейнера `backend`:
```bash
stat -c '%g' /var/run/docker.sock
```

### 2. Сборка и запуск всех 9 сервисов
```bash
docker compose -f docker-compose.local.yml up -d --build
```

Проверка статусов:
```bash
docker compose -f docker-compose.local.yml ps
```

### 3. Локальные адреса
* **Приложение (Guestbook):** `http://localhost:8080`
* **Grafana:** `http://localhost:3000` (логин/пароль из `.env`, по умолчанию `admin` / `admin`)
* **Prometheus:** `http://localhost:9090` (проверка целей в **Status → Targets**)

---

## Настройка Grafana (метрики и логи)

### Подключение источников данных (Connections → Data sources)
1. **Prometheus:** URL `http://prometheus:9090` → **Save & test**.
2. **Loki:** URL `http://loki:3100` → **Save & test**.

### Дашборды и полезные запросы
* **Метрики хоста:** импорт официального шаблона **Node Exporter Full** (ID `1860`).
* **Flask API — RPS по статус-кодам (PromQL):**
  ```promql
  sum by (status) (rate(flask_http_request_total[2m]))
  ```
* **Flask API — среднее время ответа, сек (PromQL):**
  ```promql
  rate(flask_http_request_duration_seconds_sum[5m]) / rate(flask_http_request_duration_seconds_count[5m])
  ```
* **Логи бэкенда в Explore → Loki (LogQL):**
  ```logql
  {service="backend"}
  ```
  Фильтрация только `POST`-запросов или ошибок `400`/`500`:
  ```logql
  {service="backend"} |= "POST"
  {service="backend"} |~ " (400|500) "
  ```

---

## CI/CD и Production

При пуше в ветку `main` пайплайн GitHub Actions (`.github/workflows/cicd.yml`):
1. Собирает образы `backend` (multi-stage) и `frontend` и публикует их в **GHCR** (`ghcr.io`).
2. Доставляет обновлённые `docker-compose.yml`, `nginx/default.conf` и конфиги из `monitoring/` на VPS.
3. Подтягивает свежие образы и перезапускает стек командой `docker compose up -d`.

Доступ к Grafana и Prometheus на продакшене без открытия портов в интернет:
```bash
ssh -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 <vps-alias>
```
