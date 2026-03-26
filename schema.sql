-- ═══════════════════════════════════════════
-- PulseFlow — SQLite Schema
-- Smart Digital Queue Management System
-- Kigali Health Centre, Rwanda
-- ═══════════════════════════════════════════

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ─────────────────────────────────────────
-- PATIENTS
-- Core identity record. Phone is the natural
-- lookup key for returning patients.
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patients (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    phone      TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_patients_phone ON patients(phone);

-- ─────────────────────────────────────────
-- SESSIONS
-- One session = one clinic day (or manual
-- reset). Each reset starts a new session.
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sessions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date         TEXT    NOT NULL DEFAULT (date('now','localtime')),
    started_at   TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    reset_at     TEXT,
    total_served INTEGER NOT NULL DEFAULT 0,
    is_active    INTEGER NOT NULL DEFAULT 1
);

-- ─────────────────────────────────────────
-- QUEUE TICKETS
-- One ticket per patient per session.
-- priority_level: 0=regular 1=priority 2=emergency
-- status: waiting → serving → served | noshow
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS queue_tickets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id),
    session_id     INTEGER NOT NULL REFERENCES sessions(id),
    ticket_number  TEXT    NOT NULL,
    priority_level INTEGER NOT NULL DEFAULT 0,  -- 0 regular / 1 priority / 2 emergency
    priority_notes TEXT    NOT NULL DEFAULT '', -- 'elderly','pregnant','emergency'
    status         TEXT    NOT NULL DEFAULT 'waiting',
    position       INTEGER,
    joined_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    called_at      TEXT,
    served_at      TEXT,
    notes          TEXT    NOT NULL DEFAULT '',
    UNIQUE(session_id, ticket_number)
);

CREATE INDEX IF NOT EXISTS idx_tickets_session  ON queue_tickets(session_id, status);
CREATE INDEX IF NOT EXISTS idx_tickets_status   ON queue_tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_priority ON queue_tickets(priority_level, joined_at);

-- ─────────────────────────────────────────
-- USERS
-- Staff accounts. role: 'doctor' | 'admin'
-- Passwords stored as werkzeug pbkdf2 hashes.
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'doctor',
    created_at    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    last_active   TEXT
);

-- ─────────────────────────────────────────
-- AUDIT LOGS
-- Immutable append-only event log.
-- Every meaningful action is recorded.
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_logs (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER REFERENCES users(id),
    action    TEXT    NOT NULL,
    ticket_id INTEGER REFERENCES queue_tickets(id),
    timestamp TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    details   TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_ticket    ON audit_logs(ticket_id);

-- ─────────────────────────────────────────
-- SEED — Default admin + doctor accounts
-- Passwords: admin → admin123  |  doctor → pulse123
-- Generated with werkzeug generate_password_hash
-- (replaced at runtime if not already present)
-- ─────────────────────────────────────────
INSERT OR IGNORE INTO users (username, name, password_hash, role)
VALUES
    ('admin',  'Admin Mugisha',      'PLACEHOLDER_ADMIN',  'admin'),
    ('doctor', 'Dr. Amahoro Uwase',  'PLACEHOLDER_DOCTOR', 'doctor');
