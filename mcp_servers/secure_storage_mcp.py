"""
MediMinder MCP Server — Secure Local Storage

Encrypted SQLite database for all medication and health data.
Uses SQLCipher (AES-256) when available; falls back to plain SQLite for testing/dev.

Schema:
  medications   — medication records (name, dose, schedule, rxcui, etc.)
  dose_logs     — every dose event (taken/missed) with timestamp
  symptoms      — user-reported symptom entries
  audit_events  — append-only audit trail (no deletes permitted)
"""

import asyncio
import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions
from mcp.types import Tool, TextContent
import mcp.server.stdio

# ─── Module-level state (monkeypatched in tests) ─────────────────────────────

MEDIMINDER_DIR = Path.home() / ".mediminder"
# Legacy single-file path — kept for backward compat and tests that set DB_PATH directly
DB_PATH: Path = MEDIMINDER_DIR / "vault.db"
_db_key: Optional[str] = None  # hex key for SQLCipher, set before first use

try:
    import sqlcipher3
    ENCRYPTION_AVAILABLE = True
except ImportError:
    ENCRYPTION_AVAILABLE = False

server = Server("secure-storage-mcp")

DEFAULT_USER = "default"


# ─── Database helpers ─────────────────────────────────────────────────────────

def set_database_key(hex_key: str) -> None:
    """Called by main.py after PIN authentication to enable encryption."""
    global _db_key
    _db_key = hex_key


def _db_path_for_user(user_id: str) -> Path:
    """
    Return the DB path for a given user.
    Each user gets their own vault: ~/.mediminder/users/{user_id}/vault.db
    Falls back to the legacy DB_PATH if DB_PATH was monkeypatched (e.g. in tests).
    """
    # If DB_PATH was overridden (e.g. in tests), use it for all users
    if DB_PATH != MEDIMINDER_DIR / "vault.db":
        return DB_PATH
    safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", user_id) if user_id else DEFAULT_USER
    return MEDIMINDER_DIR / "users" / safe_id / "vault.db"


def _get_connection(user_id: str = DEFAULT_USER) -> sqlite3.Connection:
    """Return a DB connection for the given user, encrypted if SQLCipher is available."""
    path = _db_path_for_user(user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    if ENCRYPTION_AVAILABLE and _db_key:
        conn = sqlcipher3.connect(str(path))
        conn.execute(f"PRAGMA key = \"x'{_db_key}'\";")
    else:
        conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS medications (
            id              TEXT PRIMARY KEY,
            name            TEXT NOT NULL,
            strength        TEXT,
            rxcui           TEXT,
            frequency       TEXT,
            status          TEXT DEFAULT 'active',
            current_pill_count  INTEGER DEFAULT 0,
            pills_per_dose  REAL DEFAULT 1.0,
            refill_alert_days INTEGER DEFAULT 7,
            scheduled_doses TEXT DEFAULT '[]',
            food_interactions TEXT DEFAULT '[]',
            common_side_effects TEXT DEFAULT '[]',
            prescriber      TEXT,
            notes           TEXT,
            added_at        TEXT,
            updated_at      TEXT
        );

        CREATE TABLE IF NOT EXISTS dose_logs (
            id              TEXT PRIMARY KEY,
            medication_id   TEXT NOT NULL,
            scheduled_at    TEXT NOT NULL,
            taken           INTEGER NOT NULL,
            taken_at        TEXT,
            notes           TEXT,
            logged_at       TEXT NOT NULL,
            FOREIGN KEY (medication_id) REFERENCES medications(id)
        );

        CREATE TABLE IF NOT EXISTS symptoms (
            id              TEXT PRIMARY KEY,
            symptom_name    TEXT NOT NULL,
            severity        TEXT,
            notes           TEXT,
            medication_id   TEXT,
            logged_at       TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            id              TEXT PRIMARY KEY,
            event_type      TEXT NOT NULL,
            payload         TEXT,
            timestamp       TEXT NOT NULL
        );
    """)
    conn.commit()


def _get_db(user_id: str = DEFAULT_USER) -> sqlite3.Connection:
    conn = _get_connection(user_id)
    _init_schema(conn)
    return conn


def _audit(conn: sqlite3.Connection, event_type: str, payload: dict) -> None:
    conn.execute(
        "INSERT INTO audit_events (id, event_type, payload, timestamp) VALUES (?, ?, ?, ?)",
        (str(uuid.uuid4()), event_type, json.dumps(payload), datetime.utcnow().isoformat())
    )


# ─── Medication CRUD ──────────────────────────────────────────────────────────

def save_medication(medication_json: str, user_id: str = DEFAULT_USER) -> dict:
    """Insert or update a medication record. Uses upsert on id."""
    med = json.loads(medication_json)
    med_id = med.get("id") or str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    med.setdefault("added_at", now)
    med["updated_at"] = now
    med["id"] = med_id

    with _get_db(user_id) as conn:
        conn.execute("""
            INSERT INTO medications
                (id, name, strength, rxcui, frequency, status,
                 current_pill_count, pills_per_dose, refill_alert_days,
                 scheduled_doses, food_interactions, common_side_effects,
                 prescriber, notes, added_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                strength=excluded.strength,
                rxcui=excluded.rxcui,
                frequency=excluded.frequency,
                status=excluded.status,
                current_pill_count=excluded.current_pill_count,
                pills_per_dose=excluded.pills_per_dose,
                refill_alert_days=excluded.refill_alert_days,
                scheduled_doses=excluded.scheduled_doses,
                food_interactions=excluded.food_interactions,
                common_side_effects=excluded.common_side_effects,
                prescriber=excluded.prescriber,
                notes=excluded.notes,
                updated_at=excluded.updated_at
        """, (
            med_id,
            med.get("name"),
            med.get("strength"),
            med.get("rxcui"),
            med.get("frequency"),
            med.get("status", "active"),
            med.get("current_pill_count", 0),
            med.get("pills_per_dose", 1.0),
            med.get("refill_alert_days", 7),
            json.dumps(med.get("scheduled_doses", [])),
            json.dumps(med.get("food_interactions", [])),
            json.dumps(med.get("common_side_effects", [])),
            med.get("prescriber"),
            med.get("notes"),
            med.get("added_at"),
            med.get("updated_at"),
        ))
        _audit(conn, "medication_saved", {"id": med_id, "name": med.get("name")})

    return {"success": True, "id": med_id}


def get_all_medications(user_id: str = DEFAULT_USER) -> dict:
    """Return all active medications."""
    with _get_db(user_id) as conn:
        rows = conn.execute(
            "SELECT * FROM medications WHERE status = 'active' ORDER BY name"
        ).fetchall()
    meds = []
    for row in rows:
        med = dict(row)
        med["scheduled_doses"] = json.loads(med.get("scheduled_doses") or "[]")
        med["food_interactions"] = json.loads(med.get("food_interactions") or "[]")
        med["common_side_effects"] = json.loads(med.get("common_side_effects") or "[]")
        meds.append(med)
    return {"medications": meds}


def get_medication(medication_id: str, user_id: str = DEFAULT_USER) -> dict:
    """Return a single medication by ID."""
    with _get_db(user_id) as conn:
        row = conn.execute(
            "SELECT * FROM medications WHERE id = ?", (medication_id,)
        ).fetchone()
    if row is None:
        return {"found": False, "medication": None}
    med = dict(row)
    med["scheduled_doses"] = json.loads(med.get("scheduled_doses") or "[]")
    med["food_interactions"] = json.loads(med.get("food_interactions") or "[]")
    med["common_side_effects"] = json.loads(med.get("common_side_effects") or "[]")
    return {"found": True, "medication": med}


def delete_medication(medication_id: str, user_id: str = DEFAULT_USER) -> dict:
    """Soft-delete a medication by setting status to 'discontinued'."""
    with _get_db(user_id) as conn:
        conn.execute(
            "UPDATE medications SET status = 'discontinued', updated_at = ? WHERE id = ?",
            (datetime.utcnow().isoformat(), medication_id)
        )
        _audit(conn, "medication_deleted", {"id": medication_id})
    return {"success": True, "id": medication_id}


# ─── Dose Logging ─────────────────────────────────────────────────────────────

def log_dose(medication_id: str, scheduled_at: str, taken: bool, notes: str = "",
             user_id: str = DEFAULT_USER) -> dict:
    """Record whether a scheduled dose was taken or missed."""
    log_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with _get_db(user_id) as conn:
        conn.execute("""
            INSERT INTO dose_logs (id, medication_id, scheduled_at, taken, taken_at, notes, logged_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            log_id, medication_id, scheduled_at,
            1 if taken else 0,
            now if taken else None,
            notes, now
        ))
        _audit(conn, "dose_logged", {"medication_id": medication_id, "taken": taken})
    return {"success": True, "log_id": log_id}


def get_dose_history(medication_id: str, days: int = 30, user_id: str = DEFAULT_USER) -> dict:
    """Return dose logs for a medication within the last N days."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    with _get_db(user_id) as conn:
        rows = conn.execute("""
            SELECT * FROM dose_logs
            WHERE medication_id = ? AND scheduled_at >= ?
            ORDER BY scheduled_at DESC
        """, (medication_id, cutoff)).fetchall()
    logs = []
    for row in rows:
        entry = dict(row)
        entry["taken"] = bool(entry["taken"])
        logs.append(entry)
    return {"dose_logs": logs}


# ─── Adherence Stats ──────────────────────────────────────────────────────────

def get_adherence_stats(days: int = 30, user_id: str = DEFAULT_USER) -> dict:
    """Calculate adherence percentage per medication over the last N days."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    with _get_db(user_id) as conn:
        meds = conn.execute(
            "SELECT id, name FROM medications WHERE status = 'active'"
        ).fetchall()
        stats = []
        for med in meds:
            rows = conn.execute("""
                SELECT taken FROM dose_logs
                WHERE medication_id = ? AND scheduled_at >= ?
            """, (med["id"], cutoff)).fetchall()
            total = len(rows)
            taken = sum(1 for r in rows if r["taken"])
            pct = round((taken / total * 100), 1) if total > 0 else 0.0
            stats.append({
                "medication_id": med["id"],
                "medication_name": med["name"],
                "total_scheduled": total,
                "total_taken": taken,
                "total_missed": total - taken,
                "adherence_percentage": pct,
            })
    return {"medications": stats, "period_days": days}


# ─── Symptom Logging ──────────────────────────────────────────────────────────

def log_symptom(symptom_name: str, severity: str = "mild", notes: str = "",
                medication_id: Optional[str] = None, user_id: str = DEFAULT_USER) -> dict:
    """Log a user-reported symptom."""
    symptom_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with _get_db(user_id) as conn:
        conn.execute("""
            INSERT INTO symptoms (id, symptom_name, severity, notes, medication_id, logged_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (symptom_id, symptom_name, severity, notes, medication_id, now))
        _audit(conn, "symptom_logged", {"symptom": symptom_name, "severity": severity})
    return {"success": True, "symptom_id": symptom_id}


def get_symptoms(days: int = 30, user_id: str = DEFAULT_USER) -> dict:
    """Return symptom logs from the last N days."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    with _get_db(user_id) as conn:
        rows = conn.execute("""
            SELECT * FROM symptoms WHERE logged_at >= ?
            ORDER BY logged_at DESC
        """, (cutoff,)).fetchall()
    return {"symptoms": [dict(r) for r in rows], "period_days": days}


# ─── Audit Log ────────────────────────────────────────────────────────────────

def get_audit_log(days: int = 30, user_id: str = DEFAULT_USER) -> dict:
    """Return the audit log for the last N days (read-only)."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    with _get_db(user_id) as conn:
        rows = conn.execute("""
            SELECT * FROM audit_events WHERE timestamp >= ?
            ORDER BY timestamp DESC
        """, (cutoff,)).fetchall()
    return {"events": [dict(r) for r in rows]}


# ─── MCP Server ───────────────────────────────────────────────────────────────

_USER_ID_PROP = {"user_id": {
    "type": "string",
    "description": "User identifier for data isolation. Use the ADK session user_id."
}}


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(name="save_medication",
             description="Save or update a medication record in the encrypted local database.",
             inputSchema={"type": "object",
                          "properties": {"medication_json": {"type": "string"}, **_USER_ID_PROP},
                          "required": ["medication_json"]}),
        Tool(name="get_all_medications",
             description="Return all active medications for this user.",
             inputSchema={"type": "object", "properties": {**_USER_ID_PROP}}),
        Tool(name="get_medication",
             description="Return a single medication by ID.",
             inputSchema={"type": "object",
                          "properties": {"medication_id": {"type": "string"}, **_USER_ID_PROP},
                          "required": ["medication_id"]}),
        Tool(name="delete_medication",
             description="Mark a medication as discontinued (soft delete).",
             inputSchema={"type": "object",
                          "properties": {"medication_id": {"type": "string"}, **_USER_ID_PROP},
                          "required": ["medication_id"]}),
        Tool(name="log_dose",
             description="Record whether a scheduled dose was taken or missed.",
             inputSchema={"type": "object",
                          "properties": {
                              "medication_id": {"type": "string"},
                              "scheduled_at": {"type": "string"},
                              "taken": {"type": "boolean"},
                              "notes": {"type": "string"},
                              **_USER_ID_PROP,
                          },
                          "required": ["medication_id", "scheduled_at", "taken"]}),
        Tool(name="get_dose_history",
             description="Return dose history for a medication.",
             inputSchema={"type": "object",
                          "properties": {
                              "medication_id": {"type": "string"},
                              "days": {"type": "integer"},
                              **_USER_ID_PROP,
                          },
                          "required": ["medication_id"]}),
        Tool(name="get_adherence_stats",
             description="Calculate per-medication adherence percentages for this user.",
             inputSchema={"type": "object",
                          "properties": {"days": {"type": "integer"}, **_USER_ID_PROP}}),
        Tool(name="log_symptom",
             description="Log a user-reported symptom or side effect.",
             inputSchema={"type": "object",
                          "properties": {
                              "symptom_name": {"type": "string"},
                              "severity": {"type": "string", "enum": ["mild", "moderate", "severe"]},
                              "notes": {"type": "string"},
                              "medication_id": {"type": "string"},
                              **_USER_ID_PROP,
                          },
                          "required": ["symptom_name"]}),
        Tool(name="get_symptoms",
             description="Return logged symptoms from the last N days for this user.",
             inputSchema={"type": "object",
                          "properties": {"days": {"type": "integer"}, **_USER_ID_PROP}}),
        Tool(name="get_audit_log",
             description="Return the append-only audit log for this user.",
             inputSchema={"type": "object",
                          "properties": {"days": {"type": "integer"}, **_USER_ID_PROP}}),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    uid = arguments.get("user_id", DEFAULT_USER)
    dispatch = {
        "save_medication": lambda a: save_medication(a["medication_json"], uid),
        "get_all_medications": lambda a: get_all_medications(uid),
        "get_medication": lambda a: get_medication(a["medication_id"], uid),
        "delete_medication": lambda a: delete_medication(a["medication_id"], uid),
        "log_dose": lambda a: log_dose(
            a["medication_id"], a["scheduled_at"], a["taken"], a.get("notes", ""), uid),
        "get_dose_history": lambda a: get_dose_history(
            a["medication_id"], a.get("days", 30), uid),
        "get_adherence_stats": lambda a: get_adherence_stats(a.get("days", 30), uid),
        "log_symptom": lambda a: log_symptom(
            a["symptom_name"], a.get("severity", "mild"),
            a.get("notes", ""), a.get("medication_id"), uid),
        "get_symptoms": lambda a: get_symptoms(a.get("days", 30), uid),
        "get_audit_log": lambda a: get_audit_log(a.get("days", 30), uid),
    }
    fn = dispatch.get(name)
    result = fn(arguments) if fn else {"error": f"Unknown tool: {name}"}
    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="secure-storage-mcp",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
