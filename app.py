from flask import Flask, request, redirect, url_for, render_template_string
import psycopg2
import os

app = Flask(__name__)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Гостевая книга DevOps</title>
    <style>
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
            background: radial-gradient(circle at top, #1e293b 0%, #0f172a 100%);
            color: #e2e8f0;
            min-height: 100vh;
            padding: 40px 16px;
            display: flex;
            justify-content: center;
        }
        .container {
            width: 100%;
            max-width: 680px;
        }
        header {
            text-align: center;
            margin-bottom: 28px;
        }
        .badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(16, 185, 129, 0.12);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            letter-spacing: 0.4px;
            margin-bottom: 14px;
        }
        .dot {
            width: 8px;
            height: 8px;
            background: #10b981;
            border-radius: 50%;
            box-shadow: 0 0 8px #10b981;
        }
        h1 {
            font-size: 2rem;
            font-weight: 700;
            color: #f8fafc;
            margin-bottom: 10px;
        }
        .notice {
            background: rgba(56, 189, 248, 0.1);
            border: 1px solid rgba(56, 189, 248, 0.25);
            color: #bae6fd;
            padding: 12px 16px;
            border-radius: 12px;
            font-size: 0.95rem;
            line-height: 1.45;
        }
        .card {
            background: rgba(30, 41, 59, 0.75);
            border: 1px solid rgba(148, 163, 184, 0.15);
            border-radius: 16px;
            padding: 24px;
            backdrop-filter: blur(10px);
            box-shadow: 0 12px 30px rgba(0, 0, 0, 0.25);
            margin-bottom: 28px;
        }
        form {
            display: flex;
            flex-direction: column;
            gap: 14px;
        }
        input, textarea {
            width: 100%;
            background: #0f172a;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 12px 14px;
            color: #f8fafc;
            font-size: 0.95rem;
            font-family: inherit;
            transition: border-color 0.2s, box-shadow 0.2s;
        }
        input:focus, textarea:focus {
            outline: none;
            border-color: #38bdf8;
            box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.15);
        }
        textarea {
            resize: vertical;
            min-height: 84px;
        }
        button {
            background: linear-gradient(135deg, #3b82f6, #06b6d4);
            color: #ffffff;
            border: none;
            border-radius: 10px;
            padding: 12px 20px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.15s, opacity 0.2s;
        }
        button:hover {
            opacity: 0.92;
            transform: translateY(-1px);
        }
        button:active {
            transform: translateY(0);
        }
        .feed-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
            padding: 0 4px;
            color: #94a3b8;
            font-size: 0.9rem;
        }
        .messages {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }
        .message-item {
            background: rgba(30, 41, 59, 0.55);
            border: 1px solid rgba(148, 163, 184, 0.12);
            border-radius: 12px;
            padding: 16px 18px;
        }
        .author {
            font-weight: 600;
            color: #38bdf8;
            margin-bottom: 6px;
            font-size: 0.95rem;
        }
        .text {
            color: #e2e8f0;
            line-height: 1.5;
            white-space: pre-wrap;
            word-break: break-word;
        }
        .empty {
            text-align: center;
            color: #64748b;
            padding: 32px 16px;
            border: 1px dashed #334155;
            border-radius: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="badge"><span class="dot"></span> SERVER ONLINE</div>
            <h1>Гостевая книга DevOps</h1>
            <div class="notice">
                Введите данные — они сразу сохранятся в базе и появятся у всех пользователей, зашедших на сервер.
            </div>
        </header>

        <div class="card">
            <form method="POST" action="/">
                <input type="text" name="name" placeholder="Ваше имя" maxlength="50" required>
                <textarea name="message" placeholder="Напишите сообщение..." required></textarea>
                <button type="submit">Опубликовать для всех</button>
            </form>
        </div>

        <div class="feed-header">
            <span>Последние записи</span>
            <span>Всего: {{ rows|length }}</span>
        </div>

        <div class="messages">
            {% if rows %}
                {% for name, message in rows %}
                    <div class="message-item">
                        <div class="author">{{ name }}</div>
                        <div class="text">{{ message }}</div>
                    </div>
                {% endfor %}
            {% else %}
                <div class="empty">Записей пока нет. Оставьте первое сообщение!</div>
            {% endif %}
        </div>
    </div>
</body>
</html>
"""

def get_db():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'db'),
        database=os.getenv('POSTGRES_DB', 'ilyadb'),
        user=os.getenv('POSTGRES_USER', 'ilya'),
        password=os.getenv('POSTGRES_PASSWORD', 'secret')
    )

@app.route('/', methods=['GET', 'POST'])
def guestbook():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS guestbook (
            id SERIAL PRIMARY KEY,
            name VARCHAR(50),
            message TEXT
        );
    """)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        message = request.form.get('message', '').strip()
        if name and message:
            cur.execute(
                "INSERT INTO guestbook (name, message) VALUES (%s, %s);",
                (name[:50], message)
            )
            conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for('guestbook'))

    cur.execute("SELECT name, message FROM guestbook ORDER BY id DESC;")
    rows = cur.fetchall()

    cur.close()
    conn.close()

    return render_template_string(HTML_TEMPLATE, rows=rows)

@app.route('/health')
def health():
    return "OK", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
