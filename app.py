"""
PulseFlow — Smart Digital Queue Management System
Flask Backend · Python 3.9+
Kigali Health Centre, Rwanda

Run:
    pip install flask werkzeug
    python app.py

The database is created automatically on first run.
Default credentials:
    Admin : admin  / admin123
    Doctor: doctor / pulse123
"""

import os
import csv
import math
import sqlite3
import threading
from datetime import datetime, date
from functools import wraps
from io import StringIO
from typing import Optional

from flask import (
    Flask, g, jsonify, request, session,
    send_from_directory, Response
)
from werkzeug.security import generate_password_hash, check_password_hash

# ═══════════════════════════════════════════
# APP SETUP
# ═══════════════════════════════════════════

app = Flask(__name__, static_folder=".", static_url_path="")
app.secret_key = os.environ.get("PULSEFLOW_SECRET", "pulseflow-dev-secret-change-in-prod")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

DB_PATH     = os.path.join(os.path.dirname(__file__), "pulseflow.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")

# Ticket prefix — change per clinic if needed
TICKET_PREFIX = "A"


# ═══════════════════════════════════════════
# DATABASE HELPERS
# ═══════════════════════════════════════════

def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection stored on Flask's g object."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql: str, args=(), one=False):
    """Run a SELECT and return Row(s)."""
    cur = get_db().execute(sql, args)
    rv  = cur.fetchone() if one else cur.fetchall()
    return rv


def execute(sql: str, args=()):
    """Run an INSERT/UPDATE/DELETE, commit, and return lastrowid."""
    db  = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


# ═══════════════════════════════════════════
# DATABASE INITIALISATION
# ═══════════════════════════════════════════

def init_db():
    """Create tables and seed default accounts on first run."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema = f.read()

    # Execute schema (skip placeholder INSERT — we handle it below)
    statements = [s.strip() for s in schema.split(";") if s.strip()
                  and "PLACEHOLDER" not in s]
    for stmt in statements:
        try:
            db.execute(stmt)
        except sqlite3.OperationalError:
            pass
    db.commit()

    # Seed default users with real hashes
    seed_users = [
        ("admin",  "Admin Mugisha",     "admin123",  "admin"),
        ("doctor", "Dr. Amahoro Uwase", "pulse123",  "doctor"),
    ]
    for username, name, password, role in seed_users:
        existing = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not existing:
            db.execute(
                "INSERT INTO users (username, name, password_hash, role) VALUES (?,?,?,?)",
                (username, name, generate_password_hash(password), role)
            )
        else:
            # Update placeholder hashes if they were inserted by raw SQL seed
            row = db.execute(
                "SELECT password_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
            if row and row["password_hash"].startswith("PLACEHOLDER"):
                db.execute(
                    "UPDATE users SET password_hash = ?, name = ? WHERE username = ?",
                    (generate_password_hash(password), name, username)
                )
    db.commit()

    # Ensure an active session exists for today
    today = date.today().isoformat()
    active = db.execute(
        "SELECT id FROM sessions WHERE date = ? AND is_active = 1", (today,)
    ).fetchone()
    if not active:
        db.execute(
            "INSERT INTO sessions (date, is_active) VALUES (?, 1)", (today,)
        )
    db.commit()
    db.close()
    print("[PulseFlow] Database ready ->", os.path.basename(DB_PATH))


# ═══════════════════════════════════════════
# AUTH HELPERS
# ═══════════════════════════════════════════

def get_active_session_id() -> Optional[int]:
    """Return the id of today's active clinic session."""
    today = date.today().isoformat()
    row = query(
        "SELECT id FROM sessions WHERE date = ? AND is_active = 1 ORDER BY id DESC LIMIT 1",
        (today,), one=True
    )
    if not row:
        # Auto-create if somehow missing
        sid = execute(
            "INSERT INTO sessions (date, is_active) VALUES (?, 1)", (today,)
        )
        return sid
    return row["id"]


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return query("SELECT * FROM users WHERE id = ?", (uid,), one=True)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            return err("Not authenticated", 401)
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            return err("Admin access required", 403)
        return f(*args, **kwargs)
    return decorated


# ═══════════════════════════════════════════
# RESPONSE HELPERS
# ═══════════════════════════════════════════

def ok(data=None):
    return jsonify({"success": True, "data": data or {}})


def err(message: str, status: int = 400):
    return jsonify({"success": False, "error": message}), status


def audit(action: str, ticket_id=None, details: str = ""):
    """Append a row to audit_logs. Silent on failure."""
    try:
        uid = session.get("user_id")
        execute(
            "INSERT INTO audit_logs (user_id, action, ticket_id, details) VALUES (?,?,?,?)",
            (uid, action, ticket_id, details)
        )
    except Exception:
        pass


# ═══════════════════════════════════════════
# PRIORITY QUEUE LOGIC
# ═══════════════════════════════════════════

def priority_sort_key(ticket):
    """
    Sort order:
      1. Emergency (level 2) — lowest key → first
      2. Priority  (level 1) — middle
      3. Regular   (level 0) — last
    Within same level: joined_at ASC (FIFO)
    """
    level_order = {2: 0, 1: 1, 0: 2}
    return (level_order.get(ticket["priority_level"], 3), ticket["joined_at"])


def get_waiting_queue(session_id: int):
    """Return waiting tickets sorted by priority then join time."""
    tickets = query(
        """
        SELECT qt.*, p.name AS patient_name, p.phone
        FROM queue_tickets qt
        JOIN patients p ON p.id = qt.patient_id
        WHERE qt.session_id = ? AND qt.status = 'waiting'
        ORDER BY qt.priority_level DESC, qt.joined_at ASC
        """,
        (session_id,)
    )
    return [dict(t) for t in tickets]


def get_full_queue(session_id: int):
    """Return all non-archived tickets for the session."""
    rows = query(
        """
        SELECT qt.*, p.name AS patient_name, p.phone
        FROM queue_tickets qt
        JOIN patients p ON p.id = qt.patient_id
        WHERE qt.session_id = ?
          AND qt.status IN ('waiting','serving')
        ORDER BY
          CASE qt.status WHEN 'serving' THEN 0 ELSE 1 END,
          CASE qt.priority_level WHEN 2 THEN 0 WHEN 1 THEN 1 ELSE 2 END,
          qt.joined_at ASC
        """,
        (session_id,)
    )
    return [dict(r) for r in rows]


def next_ticket_number(session_id: int) -> str:
    """Generate the next sequential ticket number for this session."""
    row = query(
        "SELECT COUNT(*) AS cnt FROM queue_tickets WHERE session_id = ?",
        (session_id,), one=True
    )
    n = (row["cnt"] or 0) + 1
    return f"{TICKET_PREFIX}-{n:03d}"


def calc_est_wait(position_ahead: int, session_id: int) -> int:
    """
    Estimate wait in minutes.
    Uses rolling average of served tickets this session.
    Falls back to 7 minutes if no data yet.
    """
    row = query(
        """
        SELECT AVG(
            CAST((julianday(served_at) - julianday(called_at)) * 1440 AS REAL)
        ) AS avg_mins
        FROM queue_tickets
        WHERE session_id = ?
          AND status = 'served'
          AND called_at IS NOT NULL
          AND served_at IS NOT NULL
        """,
        (session_id,), one=True
    )
    avg = row["avg_mins"] if row and row["avg_mins"] else 7.0
    avg = max(2.0, min(avg, 60.0))  # clamp 2–60 min
    return max(1, math.ceil(position_ahead * avg))


def session_stats(session_id: int) -> dict:
    """Aggregate statistics for a session."""
    counts = query(
        """
        SELECT
            SUM(CASE WHEN status = 'served'  THEN 1 ELSE 0 END) AS served,
            SUM(CASE WHEN status = 'noshow'  THEN 1 ELSE 0 END) AS noshow,
            SUM(CASE WHEN status = 'waiting' THEN 1 ELSE 0 END) AS waiting,
            SUM(CASE WHEN status = 'serving' THEN 1 ELSE 0 END) AS serving,
            SUM(CASE WHEN priority_level = 2 AND status IN ('served','serving') THEN 1 ELSE 0 END) AS emergency_served,
            SUM(CASE WHEN priority_level >= 1 AND status IN ('served','serving') THEN 1 ELSE 0 END) AS priority_served
        FROM queue_tickets
        WHERE session_id = ?
        """,
        (session_id,), one=True
    )
    avg_row = query(
        """
        SELECT AVG(
            CAST((julianday(served_at) - julianday(called_at)) * 1440 AS REAL)
        ) AS avg_mins
        FROM queue_tickets
        WHERE session_id = ? AND status = 'served'
          AND called_at IS NOT NULL AND served_at IS NOT NULL
        """,
        (session_id,), one=True
    )
    avg_wait = round(avg_row["avg_mins"] or 0, 1) if avg_row else 0

    em_waiting = query(
        "SELECT COUNT(*) AS cnt FROM queue_tickets WHERE session_id = ? AND status='waiting' AND priority_level=2",
        (session_id,), one=True
    )

    return {
        "total_served":    counts["served"]          or 0,
        "noshow_count":    counts["noshow"]          or 0,
        "waiting_count":   counts["waiting"]         or 0,
        "serving_count":   counts["serving"]         or 0,
        "emergency_count": em_waiting["cnt"]         or 0,
        "priority_served": counts["priority_served"] or 0,
        "avg_wait_mins":   avg_wait,
        "avg_consultation_mins": avg_wait,
    }


def ticket_to_dict(t: dict, session_id: int, position: int) -> dict:
    """Enrich a ticket dict with estimated wait."""
    t["est_wait_mins"]  = calc_est_wait(max(0, position - 1), session_id)
    t["total_ahead"]    = max(0, position - 1)
    return t


# ═══════════════════════════════════════════
# STATIC PAGE ROUTES
# ═══════════════════════════════════════════

@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/kiosk")
def kiosk():
    return send_from_directory(".", "kiosk.html")

@app.route("/display")
def display():
    return send_from_directory(".", "display.html")

@app.route("/staff")
def staff():
    return send_from_directory(".", "staff.html")

@app.route("/admin")
def admin_page():
    return send_from_directory(".", "admin.html")

@app.route("/design")
def design():
    return send_from_directory(".", "design_system.html")


# ═══════════════════════════════════════════
# AUTH ENDPOINTS
# ═══════════════════════════════════════════

@app.route("/auth/login", methods=["POST"])
def auth_login():
    data     = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""

    if not username or not password:
        return err("Username and password required")

    user = query(
        "SELECT * FROM users WHERE username = ?", (username,), one=True
    )
    if not user or not check_password_hash(user["password_hash"], password):
        audit("Failed login attempt", details=f"username={username}")
        return err("Invalid credentials", 401)

    session.clear()
    session["user_id"]   = user["id"]
    session["user_role"] = user["role"]
    session.permanent    = True

    execute(
        "UPDATE users SET last_active = ? WHERE id = ?",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user["id"])
    )
    audit("Staff login", details=f"role={user['role']}")

    return ok({
        "username": user["username"],
        "name":     user["name"],
        "role":     user["role"],
    })


@app.route("/auth/logout", methods=["POST"])
def auth_logout():
    audit("Staff logout")
    session.clear()
    return ok()


# ═══════════════════════════════════════════
# PATIENT / TICKET REGISTRATION
# ═══════════════════════════════════════════

@app.route("/api/register", methods=["POST"])
def api_register():
    """
    Register a patient and issue a queue ticket.
    No auth required — patients use the kiosk.
    """
    data           = request.get_json(force=True) or {}
    name           = (data.get("name") or "").strip()
    phone          = (data.get("phone") or "").strip()
    priority_level = int(data.get("priority_level", 0))
    priority_notes = (data.get("priority_notes") or "").strip()

    if not name:
        return err("Name is required")
    if not phone:
        return err("Phone number is required")
    if priority_level not in (0, 1, 2):
        priority_level = 0

    session_id = get_active_session_id()

    # Upsert patient (find by phone, create if new)
    patient = query(
        "SELECT * FROM patients WHERE phone = ?", (phone,), one=True
    )
    if patient:
        patient_id = patient["id"]
        execute("UPDATE patients SET name = ? WHERE id = ?", (name, patient_id))
    else:
        patient_id = execute(
            "INSERT INTO patients (name, phone) VALUES (?, ?)", (name, phone)
        )

    # Check for existing active ticket this session
    existing = query(
        """
        SELECT * FROM queue_tickets
        WHERE patient_id = ? AND session_id = ?
          AND status IN ('waiting','serving')
        """,
        (patient_id, session_id), one=True
    )
    if existing:
        t = dict(existing)
        waiting = get_waiting_queue(session_id)
        pos = next((i + 1 for i, w in enumerate(waiting) if w["id"] == t["id"]), 1)
        t["patient_name"]   = name
        t["est_wait_mins"]  = calc_est_wait(max(0, pos - 1), session_id)
        t["total_ahead"]    = max(0, pos - 1)
        return ok(t)

    ticket_number = next_ticket_number(session_id)

    ticket_id = execute(
        """
        INSERT INTO queue_tickets
            (patient_id, session_id, ticket_number, priority_level, priority_notes, status)
        VALUES (?, ?, ?, ?, ?, 'waiting')
        """,
        (patient_id, session_id, ticket_number, priority_level, priority_notes)
    )

    audit("Patient registered", ticket_id=ticket_id,
          details=f"ticket={ticket_number} priority={priority_level}")

    # Position in queue
    waiting = get_waiting_queue(session_id)
    pos = next((i + 1 for i, w in enumerate(waiting) if w["id"] == ticket_id), 1)
    est_wait = calc_est_wait(max(0, pos - 1), session_id)

    return ok({
        "id":             ticket_id,
        "ticket_number":  ticket_number,
        "patient_name":   name,
        "priority_level": priority_level,
        "priority_notes": priority_notes,
        "status":         "waiting",
        "position":       pos,
        "total_ahead":    max(0, pos - 1),
        "est_wait_mins":  est_wait,
        "joined_at":      datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })


# ═══════════════════════════════════════════
# QUEUE STATE
# ═══════════════════════════════════════════

@app.route("/api/queue")
def api_queue():
    """Full current queue — used by staff dashboard."""
    session_id = get_active_session_id()
    queue      = get_full_queue(session_id)
    stats      = session_stats(session_id)

    # Enrich with est_wait
    waiting_pos = 1
    for t in queue:
        if t["status"] == "waiting":
            t["est_wait_mins"] = calc_est_wait(waiting_pos - 1, session_id)
            t["total_ahead"]   = waiting_pos - 1
            t["wait_mins"]     = _elapsed_mins(t["joined_at"])
            waiting_pos       += 1
        else:
            t["est_wait_mins"] = 0
            t["total_ahead"]   = 0
            t["wait_mins"]     = _elapsed_mins(t["joined_at"])

    return ok({"queue": queue, "stats": stats})


@app.route("/api/queue/display")
def api_queue_display():
    """
    Lightweight payload for the TV display — poll every 5s.
    Returns: serving_now, next_3, stats.
    """
    session_id = get_active_session_id()
    stats      = session_stats(session_id)

    serving = query(
        """
        SELECT qt.*, p.name AS patient_name
        FROM queue_tickets qt JOIN patients p ON p.id = qt.patient_id
        WHERE qt.session_id = ? AND qt.status = 'serving'
        ORDER BY qt.called_at DESC LIMIT 1
        """,
        (session_id,), one=True
    )

    next_3 = query(
        """
        SELECT qt.*, p.name AS patient_name
        FROM queue_tickets qt JOIN patients p ON p.id = qt.patient_id
        WHERE qt.session_id = ? AND qt.status = 'waiting'
        ORDER BY
            CASE qt.priority_level WHEN 2 THEN 0 WHEN 1 THEN 1 ELSE 2 END,
            qt.joined_at ASC
        LIMIT 3
        """,
        (session_id,)
    )

    next_enriched = []
    for i, t in enumerate(next_3):
        d = dict(t)
        d["est_wait_mins"] = calc_est_wait(i, session_id)
        next_enriched.append(d)

    return ok({
        "serving": dict(serving) if serving else None,
        "next":    next_enriched,
        "stats":   stats,
    })


# ═══════════════════════════════════════════
# STAFF ACTIONS
# ═══════════════════════════════════════════

@app.route("/api/call-next", methods=["POST"])
@login_required
def api_call_next():
    """
    Mark the next priority patient as 'serving'.
    Clears any previously serving patient first (edge case).
    """
    session_id = get_active_session_id()

    # If someone is already serving, keep them (frontend handles warning)
    serving = query(
        "SELECT * FROM queue_tickets WHERE session_id = ? AND status = 'serving'",
        (session_id,), one=True
    )

    waiting = get_waiting_queue(session_id)
    if not waiting:
        return err("Queue is empty — no patients waiting")

    next_ticket = waiting[0]  # already priority-sorted

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    execute(
        "UPDATE queue_tickets SET status = 'serving', called_at = ? WHERE id = ?",
        (now, next_ticket["id"])
    )
    audit("Patient called", ticket_id=next_ticket["id"],
          details=f"ticket={next_ticket['ticket_number']}")

    patient = query(
        "SELECT name FROM patients WHERE id = ?", (next_ticket["patient_id"],), one=True
    )

    return ok({
        "id":             next_ticket["id"],
        "ticket_number":  next_ticket["ticket_number"],
        "patient_name":   patient["name"] if patient else "",
        "priority_level": next_ticket["priority_level"],
        "priority_notes": next_ticket["priority_notes"],
        "joined_at":      next_ticket["joined_at"],
        "called_at":      now,
        "wait_mins":      _elapsed_mins(next_ticket["joined_at"]),
        "notes":          next_ticket["notes"] or "",
    })


@app.route("/api/mark-served", methods=["POST"])
@login_required
def api_mark_served():
    data      = request.get_json(force=True) or {}
    ticket_id = data.get("ticket_id")
    if not ticket_id:
        return err("ticket_id required")

    ticket = query("SELECT * FROM queue_tickets WHERE id = ?", (ticket_id,), one=True)
    if not ticket:
        return err("Ticket not found", 404)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    execute(
        "UPDATE queue_tickets SET status = 'served', served_at = ? WHERE id = ?",
        (now, ticket_id)
    )
    execute(
        "UPDATE sessions SET total_served = total_served + 1 WHERE id = ?",
        (ticket["session_id"],)
    )
    audit("Patient served", ticket_id=ticket_id,
          details=f"ticket={ticket['ticket_number']}")
    return ok({"ticket_id": ticket_id, "served_at": now})


@app.route("/api/mark-noshow", methods=["POST"])
@login_required
def api_mark_noshow():
    data      = request.get_json(force=True) or {}
    ticket_id = data.get("ticket_id")
    if not ticket_id:
        return err("ticket_id required")

    ticket = query("SELECT * FROM queue_tickets WHERE id = ?", (ticket_id,), one=True)
    if not ticket:
        return err("Ticket not found", 404)

    execute(
        "UPDATE queue_tickets SET status = 'noshow' WHERE id = ?", (ticket_id,)
    )
    audit("No-show recorded", ticket_id=ticket_id,
          details=f"ticket={ticket['ticket_number']}")
    return ok({"ticket_id": ticket_id})


@app.route("/api/priority", methods=["POST"])
@login_required
def api_priority():
    data           = request.get_json(force=True) or {}
    ticket_id      = data.get("ticket_id")
    priority_level = int(data.get("priority_level", 1))

    if not ticket_id:
        return err("ticket_id required")
    if priority_level not in (0, 1, 2):
        return err("priority_level must be 0, 1, or 2")

    ticket = query("SELECT * FROM queue_tickets WHERE id = ?", (ticket_id,), one=True)
    if not ticket:
        return err("Ticket not found", 404)

    old_level = ticket["priority_level"]
    execute(
        "UPDATE queue_tickets SET priority_level = ? WHERE id = ?",
        (priority_level, ticket_id)
    )
    audit("Priority escalated", ticket_id=ticket_id,
          details=f"ticket={ticket['ticket_number']} {old_level}→{priority_level}")
    return ok({"ticket_id": ticket_id, "priority_level": priority_level})


@app.route("/api/notes", methods=["POST"])
@login_required
def api_notes():
    data      = request.get_json(force=True) or {}
    ticket_id = data.get("ticket_id")
    notes     = (data.get("notes") or "").strip()

    if not ticket_id:
        return err("ticket_id required")

    ticket = query("SELECT id FROM queue_tickets WHERE id = ?", (ticket_id,), one=True)
    if not ticket:
        return err("Ticket not found", 404)

    execute("UPDATE queue_tickets SET notes = ? WHERE id = ?", (notes, ticket_id))
    audit("Note saved", ticket_id=ticket_id)
    return ok({"ticket_id": ticket_id})


# ═══════════════════════════════════════════
# TICKET LOOKUP (for kiosk Check My Number)
# ═══════════════════════════════════════════

@app.route("/api/ticket/<ticket_number>")
def api_ticket_by_number(ticket_number):
    """Look up a ticket by number — used by kiosk polling."""
    session_id = get_active_session_id()
    ticket = query(
        """
        SELECT qt.*, p.name AS patient_name, p.phone
        FROM queue_tickets qt JOIN patients p ON p.id = qt.patient_id
        WHERE qt.session_id = ? AND qt.ticket_number = ?
        """,
        (session_id, ticket_number.upper()), one=True
    )
    if not ticket:
        return err("Ticket not found", 404)

    t = dict(ticket)
    if t["status"] == "waiting":
        waiting = get_waiting_queue(session_id)
        pos = next((i + 1 for i, w in enumerate(waiting) if w["id"] == t["id"]), 1)
        t["total_ahead"]   = max(0, pos - 1)
        t["est_wait_mins"] = calc_est_wait(max(0, pos - 1), session_id)
    else:
        t["total_ahead"]   = 0
        t["est_wait_mins"] = 0
    return ok(t)


@app.route("/api/ticket/phone/<path:phone>")
def api_ticket_by_phone(phone):
    """Look up active ticket by phone number — kiosk 'Check My Number'."""
    session_id = get_active_session_id()
    ticket = query(
        """
        SELECT qt.*, p.name AS patient_name, p.phone
        FROM queue_tickets qt JOIN patients p ON p.id = qt.patient_id
        WHERE p.phone = ? AND qt.session_id = ?
          AND qt.status IN ('waiting','serving')
        ORDER BY qt.joined_at DESC LIMIT 1
        """,
        (phone.strip(), session_id), one=True
    )
    if not ticket:
        return err("No active ticket for this phone number", 404)

    t = dict(ticket)
    if t["status"] == "waiting":
        waiting = get_waiting_queue(session_id)
        pos = next((i + 1 for i, w in enumerate(waiting) if w["id"] == t["id"]), 1)
        t["total_ahead"]   = max(0, pos - 1)
        t["est_wait_mins"] = calc_est_wait(max(0, pos - 1), session_id)
    else:
        t["total_ahead"]   = 0
        t["est_wait_mins"] = 0
    return ok(t)


# ═══════════════════════════════════════════
# STATISTICS
# ═══════════════════════════════════════════

@app.route("/api/stats")
def api_stats():
    session_id = get_active_session_id()
    stats = session_stats(session_id)

    # Peak hour
    peak_row = query(
        """
        SELECT strftime('%H', served_at) AS hour, COUNT(*) AS cnt
        FROM queue_tickets
        WHERE session_id = ? AND status = 'served' AND served_at IS NOT NULL
        GROUP BY hour ORDER BY cnt DESC LIMIT 1
        """,
        (session_id,), one=True
    )
    if peak_row:
        h = int(peak_row["hour"])
        stats["peak_hour"] = f"{h % 12 or 12}{'am' if h < 12 else 'pm'}"
    else:
        stats["peak_hour"] = "—"

    # Session start time
    sess = query("SELECT started_at FROM sessions WHERE id = ?", (session_id,), one=True)
    if sess:
        stats["session_start"] = sess["started_at"][11:16]  # HH:MM

    return ok(stats)


# ═══════════════════════════════════════════
# ADMIN — RESET SESSION
# ═══════════════════════════════════════════

@app.route("/api/reset", methods=["POST"])
@login_required
@admin_required
def api_reset():
    """
    Archive current session and start a fresh one.
    All served/noshow records are preserved.
    Waiting/serving tickets are force-closed as noshow.
    """
    session_id = get_active_session_id()
    now        = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Close lingering waiting/serving tickets
    execute(
        "UPDATE queue_tickets SET status = 'noshow' WHERE session_id = ? AND status IN ('waiting','serving')",
        (session_id,)
    )

    # Archive old session
    execute(
        "UPDATE sessions SET is_active = 0, reset_at = ? WHERE id = ?",
        (now, session_id)
    )

    # Open a new session
    new_sid = execute(
        "INSERT INTO sessions (date, is_active) VALUES (?, 1)",
        (date.today().isoformat(),)
    )

    audit("Queue reset", details=f"old_session={session_id} new_session={new_sid}")
    return ok({"new_session_id": new_sid})


# ═══════════════════════════════════════════
# ADMIN — AUDIT LOG
# ═══════════════════════════════════════════

@app.route("/api/audit")
@login_required
@admin_required
def api_audit():
    page     = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    offset   = (page - 1) * per_page

    rows = query(
        """
        SELECT al.*, u.name AS user_name, qt.ticket_number
        FROM audit_logs al
        LEFT JOIN users u ON u.id = al.user_id
        LEFT JOIN queue_tickets qt ON qt.id = al.ticket_id
        ORDER BY al.timestamp DESC
        LIMIT ? OFFSET ?
        """,
        (per_page, offset)
    )
    total = query("SELECT COUNT(*) AS cnt FROM audit_logs", one=True)["cnt"]

    return ok({
        "logs":  [dict(r) for r in rows],
        "total": total,
        "page":  page,
        "pages": math.ceil(total / per_page),
    })


# ═══════════════════════════════════════════
# ADMIN — DAILY REPORT + CSV EXPORT
# ═══════════════════════════════════════════

@app.route("/api/export")
@login_required
def api_export():
    """
    GET /api/export          → JSON (for admin report chart)
    GET /api/export?fmt=csv  → CSV download
    """
    session_id = get_active_session_id()
    fmt        = request.args.get("fmt", "json")

    rows = query(
        """
        SELECT
            strftime('%H', served_at) AS hour_str,
            COUNT(*) AS total,
            SUM(CASE WHEN priority_level = 2 THEN 1 ELSE 0 END) AS emergency,
            SUM(CASE WHEN status = 'noshow'  THEN 1 ELSE 0 END) AS noshow,
            SUM(CASE WHEN priority_level >= 1 THEN 1 ELSE 0 END) AS priority,
            AVG(CAST((julianday(served_at) - julianday(called_at)) * 1440 AS REAL)) AS avg_wait
        FROM queue_tickets
        WHERE session_id = ? AND served_at IS NOT NULL
        GROUP BY hour_str
        ORDER BY hour_str ASC
        """,
        (session_id,)
    )

    # Build a 7am–5pm grid even if some hours have no data
    hour_map = {r["hour_str"]: dict(r) for r in rows}
    report   = []
    HOURS    = [f"{h:02d}" for h in range(7, 18)]
    LABELS   = {f"{h:02d}": (f"{h % 12 or 12}{'am' if h < 12 else 'pm'}") for h in range(7, 18)}

    for h in HOURS:
        row = hour_map.get(h, {})
        report.append({
            "hour":      LABELS[h],
            "total":     row.get("total",     0),
            "emergency": row.get("emergency", 0),
            "noshow":    row.get("noshow",    0),
            "priority":  row.get("priority",  0),
            "avg_wait":  round(row.get("avg_wait") or 0, 1),
        })

    if fmt == "csv":
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Hour", "Served", "Emergency", "No-Show", "Priority", "Avg Wait (min)"])
        for r in report:
            writer.writerow([r["hour"], r["total"], r["emergency"], r["noshow"], r["priority"], r["avg_wait"]])
        output   = buf.getvalue()
        filename = f"pulseflow-{date.today().isoformat()}.csv"
        return Response(
            output,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    audit("Daily report exported", details=f"session={session_id}")
    return ok(report)


# ═══════════════════════════════════════════
# ADMIN — USER MANAGEMENT
# ═══════════════════════════════════════════

@app.route("/api/users", methods=["GET"])
@login_required
@admin_required
def api_users_list():
    rows = query(
        "SELECT id, username, name, role, created_at, last_active FROM users ORDER BY id"
    )
    return ok([dict(r) for r in rows])


@app.route("/api/users", methods=["POST"])
@login_required
@admin_required
def api_users_create():
    data     = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip().lower()
    name     = (data.get("name")     or "").strip()
    password = (data.get("password") or "").strip()
    role     = data.get("role", "doctor")

    if not username or not name or not password:
        return err("username, name, and password are required")
    if len(password) < 6:
        return err("Password must be at least 6 characters")
    if role not in ("doctor", "admin"):
        role = "doctor"

    existing = query("SELECT id FROM users WHERE username = ?", (username,), one=True)
    if existing:
        return err(f"Username '{username}' already exists")

    uid = execute(
        "INSERT INTO users (username, name, password_hash, role) VALUES (?,?,?,?)",
        (username, name, generate_password_hash(password), role)
    )
    audit("User created", details=f"username={username} role={role}")
    return ok({"id": uid, "username": username, "name": name, "role": role,
               "created_at": datetime.now().strftime("%Y-%m-%d"), "last_active": "—"})


@app.route("/api/users/<int:uid>", methods=["DELETE"])
@login_required
@admin_required
def api_users_delete(uid):
    if uid == session.get("user_id"):
        return err("Cannot delete your own account")
    user = query("SELECT * FROM users WHERE id = ?", (uid,), one=True)
    if not user:
        return err("User not found", 404)
    execute("DELETE FROM users WHERE id = ?", (uid,))
    audit("User removed", details=f"username={user['username']}")
    return ok()


# ═══════════════════════════════════════════
# HEATMAP DATA (admin analytics)
# ═══════════════════════════════════════════

@app.route("/api/heatmap")
@login_required
@admin_required
def api_heatmap():
    """
    Return a 7×12 matrix of patient counts (last 7 days × 7am–6pm).
    """
    rows = query(
        """
        SELECT
            strftime('%w', qt.served_at) AS weekday,
            strftime('%H', qt.served_at) AS hour_str,
            COUNT(*) AS cnt
        FROM queue_tickets qt
        WHERE qt.status = 'served'
          AND qt.served_at >= datetime('now', '-7 days', 'localtime')
        GROUP BY weekday, hour_str
        """
    )

    DAYS  = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]
    HOURS = list(range(7, 19))   # 7am–6pm
    data  = {d: {h: 0 for h in HOURS} for d in DAYS}

    for r in rows:
        day  = DAYS[int(r["weekday"])]
        hour = int(r["hour_str"])
        if hour in HOURS:
            data[day][hour] = r["cnt"]

    return ok({"days": DAYS, "hours": HOURS, "data": data})


# ═══════════════════════════════════════════
# BACKGROUND THREAD — AUTO-ADVANCE MONITOR
# ═══════════════════════════════════════════

_stop_monitor = threading.Event()

def _background_monitor():
    """
    Runs every 30 seconds.
    Checks if any ticket has been in 'serving' status for > 30 minutes
    without being acted on. Sets a reminder flag in audit_logs.
    (Frontend polls /api/queue and can surface this warning.)
    """
    with app.app_context():
        while not _stop_monitor.is_set():
            try:
                db = sqlite3.connect(DB_PATH)
                db.row_factory = sqlite3.Row

                stale = db.execute(
                    """
                    SELECT qt.id, qt.ticket_number, qt.called_at,
                           p.name AS patient_name
                    FROM queue_tickets qt
                    JOIN patients p ON p.id = qt.patient_id
                    WHERE qt.status = 'serving'
                      AND qt.called_at IS NOT NULL
                      AND (julianday('now','localtime') - julianday(qt.called_at)) * 1440 > 30
                    """
                ).fetchall()

                for row in stale:
                    # Check if we already logged a reminder in the last 5 mins
                    already = db.execute(
                        """
                        SELECT id FROM audit_logs
                        WHERE ticket_id = ?
                          AND action = 'Long consultation warning'
                          AND (julianday('now','localtime') - julianday(timestamp)) * 1440 < 5
                        """,
                        (row["id"],)
                    ).fetchone()

                    if not already:
                        db.execute(
                            """
                            INSERT INTO audit_logs (action, ticket_id, details)
                            VALUES ('Long consultation warning', ?, ?)
                            """,
                            (row["id"],
                             f"ticket={row['ticket_number']} patient={row['patient_name']} "
                             f"called_at={row['called_at']}")
                        )
                        db.commit()
                        print(f"[Monitor] Long consultation: {row['ticket_number']}")

                db.close()
            except Exception as exc:
                print(f"[Monitor] Error: {exc}")

            _stop_monitor.wait(30)


# ═══════════════════════════════════════════
# CORS — allow LAN requests from display TVs
# ═══════════════════════════════════════════

@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    return response

@app.route("/api/<path:path>", methods=["OPTIONS"])
def options_handler(path):
    return "", 204


# ═══════════════════════════════════════════
# ERROR HANDLERS
# ═══════════════════════════════════════════

@app.errorhandler(404)
def not_found(e):
    return err("Not found", 404)

@app.errorhandler(405)
def method_not_allowed(e):
    return err("Method not allowed", 405)

@app.errorhandler(500)
def server_error(e):
    return err("Internal server error", 500)


# ═══════════════════════════════════════════
# UTILITY
# ═══════════════════════════════════════════

def _elapsed_mins(dt_str: str) -> int:
    """Minutes elapsed since a datetime string (localtime)."""
    if not dt_str:
        return 0
    try:
        then = datetime.strptime(dt_str[:19], "%Y-%m-%d %H:%M:%S")
        return max(0, int((datetime.now() - then).total_seconds() / 60))
    except Exception:
        return 0


# ═══════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════

# WSGI (PythonAnywhere, gunicorn, etc.) imports this module without running __main__ —
# ensure DB exists on load, not only when using `python app.py`.
init_db()

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════╗
║   PulseFlow — Queue Management       ║
║   Kigali Health Centre, Rwanda       ║
╠══════════════════════════════════════╣
║  Kiosk  → http://localhost:5000/     ║
║  Display→ http://localhost:5000/display ║
║  Staff  → http://localhost:5000/staff   ║
║  Admin  → http://localhost:5000/admin   ║
║  Design → http://localhost:5000/design  ║
╠══════════════════════════════════════╣
║  Admin : admin  / admin123           ║
║  Doctor: doctor / pulse123           ║
╚══════════════════════════════════════╝
    """)

    # Start background monitor thread
    monitor = threading.Thread(target=_background_monitor, daemon=True)
    monitor.start()

    try:
        app.run(
            host="0.0.0.0",    # bind to all interfaces → LAN accessible
            port=5000,
            debug=False,        # set True for dev reloading
            use_reloader=False, # must be False when using threads
        )
    finally:
        _stop_monitor.set()
