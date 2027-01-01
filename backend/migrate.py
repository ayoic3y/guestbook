import os
from pathlib import Path
import psycopg2

conn = psycopg2.connect(
    host=os.getenv('DB_HOST', 'db'),
    database=os.getenv('POSTGRES_DB', 'ilyadb'),
    user=os.getenv('POSTGRES_USER', 'ilya'),
    password=os.getenv('POSTGRES_PASSWORD', 'secret')
)

try:
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

        cur.execute("SELECT version FROM schema_migrations;")
        applied = {row[0] for row in cur.fetchall()}

        for path in sorted(Path("migrations").glob("*.sql")):
            if path.name not in applied:
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute("INSERT INTO schema_migrations (version) VALUES (%s);", (path.name,))
                conn.commit()
                print(f"Applied migration: {path.name}")
finally:
    conn.close()
