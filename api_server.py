"""
Agape EduMate — Web API Server
Serves the Mini App frontend and a lightweight JSON API for resources.

Run alongside bot.py:
    python api_server.py

Requires: pip install flask flask-cors --break-system-packages
"""

import os
import json
import sqlite3
import logging
from flask import Flask, jsonify, request, send_from_directory, abort
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "edumate.db")
PORT = int(os.getenv("API_PORT", 5000))
SECRET_TOKEN = os.getenv("BOT_TOKEN", "")   # reuse bot token as a basic API secret

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="webapp", static_url_path="/webapp")
CORS(app)   # Allow Telegram WebApp to call the API from any origin


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ── GET /api/resources ────────────────────────────────────────────────────────
@app.route("/api/resources")
def api_resources():
    """
    Query params:
      class   — e.g. P4
      subject — e.g. Mathematics
    Returns a JSON array of resource objects.
    """
    class_name = request.args.get("class")
    subject    = request.args.get("subject")

    with get_conn() as conn:
        if class_name and subject:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources WHERE class=? AND subject=? ORDER BY created_at DESC",
                (class_name, subject)
            ).fetchall()
        elif class_name:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources WHERE class=? ORDER BY created_at DESC",
                (class_name,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources ORDER BY created_at DESC LIMIT 100"
            ).fetchall()

    return jsonify([dict(r) for r in rows])


# ── GET /api/resource/<id> ────────────────────────────────────────────────────
@app.route("/api/resource/<int:resource_id>")
def api_resource(resource_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, class, subject, topic, file_name, file_type, created_at "
            "FROM resources WHERE id=?", (resource_id,)
        ).fetchone()
    if not row:
        abort(404, description="Resource not found")
    return jsonify(dict(row))


# ── GET /api/stats ────────────────────────────────────────────────────────────
@app.route("/api/stats")
def api_stats():
    with get_conn() as conn:
        total_users     = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_resources = conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        total_downloads = conn.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
    return jsonify({
        "users":     total_users,
        "resources": total_resources,
        "downloads": total_downloads,
    })


# ── GET /webapp/ — Serve Mini App ─────────────────────────────────────────────
@app.route("/")
def root():
    return send_from_directory("webapp", "index.html")


@app.route("/webapp/")
def webapp_index():
    return send_from_directory("webapp", "index.html")


# ── Health check ──────────────────────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Agape EduMate API"})


if __name__ == "__main__":
    logger.info(f"🌐 EduMate API running on http://0.0.0.0:{PORT}")
    app.run(host="0.0.0.0", port=PORT, debug=False)
