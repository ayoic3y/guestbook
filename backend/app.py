from prometheus_flask_exporter import PrometheusMetrics
from flask import Flask, request, jsonify
import psycopg2
import os

app = Flask(__name__)

metrics = PrometheusMetrics(app)

def get_db():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'db'),
        database=os.getenv('POSTGRES_DB', 'ilyadb'),
        user=os.getenv('POSTGRES_USER', 'ilya'),
        password=os.getenv('POSTGRES_PASSWORD', 'secret')
    )


def ensure_table(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS guestbook (
            id SERIAL PRIMARY KEY,
            name VARCHAR(50),
            message TEXT
        );
    """)


@app.route('/api/messages', methods=['GET'])
def get_messages():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            ensure_table(cur)
            cur.execute("SELECT id, name, message FROM guestbook ORDER BY id DESC;")
            rows = cur.fetchall()
        data = [{"id": r[0], "name": r[1], "message": r[2]} for r in rows]
        return jsonify(data), 200
    finally:
        conn.close()


@app.route('/api/messages', methods=['POST'])
def create_message():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get('name', '')).strip()
    message = str(payload.get('message', '')).strip()

    if not name or not message:
        return jsonify({"error": "Имя и сообщение обязательны"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            ensure_table(cur)
            cur.execute(
                "INSERT INTO guestbook (name, message) VALUES (%s, %s) RETURNING id;",
                (name[:50], message)
            )
            new_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({"id": new_id, "name": name[:50], "message": message}), 201
    finally:
        conn.close()


@app.route('/api/health', methods=['GET'])
@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "OK"}), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
