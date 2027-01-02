from prometheus_fastapi_instrumentator import Instrumentator
from fastapi import FastAPI, Body
from fastapi.responses import JSONResponse
import psycopg2
import os

app = FastAPI()

Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(app)


def get_db():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'db'),
        database=os.getenv('POSTGRES_DB', 'ilyadb'),
        user=os.getenv('POSTGRES_USER', 'ilya'),
        password=os.getenv('POSTGRES_PASSWORD', 'secret')
    )


@app.get('/api/messages')
def get_messages():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, message, created_at FROM guestbook ORDER BY id DESC;")
            rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "message": r[2], "created_at": r[3]} for r in rows]
    finally:
        conn.close()


@app.post('/api/messages', status_code=201)
def create_message(payload: dict = Body(default_factory=dict)):
    name = str(payload.get('name', '')).strip()
    message = str(payload.get('message', '')).strip()

    if not name or not message:
        return JSONResponse({"error": "Имя и сообщение обязательны"}, status_code=400)

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO guestbook (name, message) VALUES (%s, %s) RETURNING id, created_at;",
                (name[:50], message)
            )
            new_id, created_at = cur.fetchone()
        conn.commit()
        return {"id": new_id, "name": name[:50], "message": message, "created_at": created_at}
    finally:
        conn.close()


@app.get('/api/health')
@app.get('/health')
def health():
    return {"status": "OK"}
