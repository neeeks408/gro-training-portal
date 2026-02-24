"""
GRO Training Portal — Flask backend
Stores per-user AI pathway status keyed by @meta.com email.
"""

import sqlite3
import re
import os
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder=".", static_url_path="")

DB_PATH = os.path.join(os.path.dirname(__file__), "gro_status.db")

# ── Database setup ──────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_status (
                email       TEXT PRIMARY KEY,
                foundations TEXT NOT NULL DEFAULT 'not-started',
                designer    TEXT NOT NULL DEFAULT 'not-started',
                builder     TEXT NOT NULL DEFAULT 'not-started',
                architect   TEXT NOT NULL DEFAULT 'not-started',
                updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

init_db()

# ── Helpers ─────────────────────────────────────────────────────────────────

VALID_EMAIL = re.compile(r'^[a-zA-Z0-9._%+\-]+@meta\.com$')
VALID_STATUSES = {'not-started', 'in-progress', 'completed', 'not-applicable'}
PATHWAYS = ('foundations', 'designer', 'builder', 'architect')

def validate_email(email):
    return bool(VALID_EMAIL.match(email.strip().lower()))

def validate_status(value):
    return value in VALID_STATUSES

# ── API routes ───────────────────────────────────────────────────────────────

@app.route("/api/status", methods=["GET"])
def get_status():
    email = request.args.get("email", "").strip().lower()
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid @meta.com email address."}), 400

    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM user_status WHERE email = ?", (email,)
        ).fetchone()

    if row:
        return jsonify({
            "email": row["email"],
            "foundations": row["foundations"],
            "designer": row["designer"],
            "builder": row["builder"],
            "architect": row["architect"],
            "updated_at": row["updated_at"],
            "found": True
        })
    else:
        # Return defaults for a new user
        return jsonify({
            "email": email,
            "foundations": "not-started",
            "designer": "not-started",
            "builder": "not-started",
            "architect": "not-started",
            "updated_at": None,
            "found": False
        })

@app.route("/api/status", methods=["POST"])
def save_status():
    data = request.get_json(force=True)
    if not data:
        return jsonify({"error": "Invalid JSON body."}), 400

    email = data.get("email", "").strip().lower()
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid @meta.com email address."}), 400

    statuses = {}
    for p in PATHWAYS:
        val = data.get(p, "not-started")
        if not validate_status(val):
            return jsonify({"error": f"Invalid status value for {p}: {val}"}), 400
        statuses[p] = val

    with get_db() as conn:
        conn.execute("""
            INSERT INTO user_status (email, foundations, designer, builder, architect, updated_at)
            VALUES (:email, :foundations, :designer, :builder, :architect, CURRENT_TIMESTAMP)
            ON CONFLICT(email) DO UPDATE SET
                foundations = excluded.foundations,
                designer    = excluded.designer,
                builder     = excluded.builder,
                architect   = excluded.architect,
                updated_at  = CURRENT_TIMESTAMP
        """, {"email": email, **statuses})
        conn.commit()

    return jsonify({"success": True, "email": email})

# ── Serve the frontend ───────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory(".", "index.html")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
