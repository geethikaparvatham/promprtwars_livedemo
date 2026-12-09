"""SQLite database schema, indexes, migrations, and CRUD helpers for Lost & Found Detective."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

_IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
DB_PATH = (
    "/tmp/lost_and_found.db"
    if _IS_VERCEL
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "lost_and_found.db")
)

_TABLE_COLUMNS: dict[str, set[str]] = {
    "items": {
        "type",
        "reporter_name",
        "contact_email",
        "image_path",
        "description",
        "timestamp",
        "location",
        "category",
        "color",
        "brand",
        "features",
        "caption",
        "hidden_detail",
        "embedding_json",
        "status",
        "created_at",
    },
    "matches": {
        "lost_id",
        "found_id",
        "score",
        "breakdown_json",
        "reason",
        "status",
    },
    "verifications": {
        "match_id",
        "questions_json",
        "answers_json",
        "verdict",
        "confidence",
        "attempts",
        "ai_recommendation",
        "reviewed_by",
        "review_notes",
    },
    "notifications": {
        "to_email",
        "subject",
        "body",
        "created_at",
    },
    "agent_log": {
        "match_id",
        "step",
        "status",
        "detail",
        "created_at",
    },
    "recovery_requests": {
        "match_id",
        "requested_by",
        "reviewer_email",
        "review_status",
        "review_notes",
        "finder_confirmed",
        "finder_confirmed_at",
        "owner_confirmed",
        "owner_confirmed_at",
        "pickup_location",
        "pickup_slot",
        "status",
        "created_at",
        "updated_at",
    },
}

_SUMMARY_ITEM_COLUMNS = (
    "id, type, reporter_name, contact_email, image_path, description, "
    "timestamp, location, category, color, brand, features, caption, status, created_at"
)

_JSON_FIELDS = {
    "embedding_json",
    "breakdown_json",
    "questions_json",
    "answers_json",
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _resolve_db_path(db_path: str | None) -> str:
    return db_path if db_path is not None else DB_PATH


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row access by column name and FK enforcement."""
    conn = sqlite3.connect(_resolve_db_path(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def _db_session(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager that commits on success, rolls back on error, and always closes conn."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl_type: str) -> None:
    if table not in _TABLE_COLUMNS:
        raise ValueError(f"Invalid table: {table}")
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def init_db(db_path: str | None = None) -> None:
    """Create all tables and performance indexes non-destructively."""
    schema_sql = """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT NOT NULL CHECK(type IN ('lost', 'found')),
        reporter_name TEXT NOT NULL,
        contact_email TEXT NOT NULL,
        image_path TEXT,
        description TEXT NOT NULL,
        timestamp TEXT,
        location TEXT,
        category TEXT,
        color TEXT,
        brand TEXT,
        features TEXT,
        caption TEXT,
        hidden_detail TEXT,
        embedding_json TEXT,
        status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'matched', 'recovered', 'review')),
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lost_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
        found_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
        score REAL NOT NULL,
        breakdown_json TEXT,
        reason TEXT,
        status TEXT NOT NULL DEFAULT 'pending'
    );

    CREATE TABLE IF NOT EXISTS verifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
        questions_json TEXT,
        answers_json TEXT,
        verdict TEXT,
        confidence REAL,
        attempts INTEGER NOT NULL DEFAULT 0,
        ai_recommendation TEXT,
        reviewed_by TEXT,
        review_notes TEXT
    );

    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        to_email TEXT NOT NULL,
        subject TEXT NOT NULL,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS agent_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER REFERENCES matches(id) ON DELETE SET NULL,
        step TEXT NOT NULL,
        status TEXT NOT NULL,
        detail TEXT,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS recovery_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL UNIQUE REFERENCES matches(id) ON DELETE CASCADE,
        requested_by TEXT NOT NULL,
        reviewer_email TEXT,
        review_status TEXT NOT NULL DEFAULT 'pending_review'
            CHECK(review_status IN ('pending_review', 'approved', 'rejected')),
        review_notes TEXT,
        finder_confirmed INTEGER NOT NULL DEFAULT 0,
        finder_confirmed_at TEXT,
        owner_confirmed INTEGER NOT NULL DEFAULT 0,
        owner_confirmed_at TEXT,
        pickup_location TEXT,
        pickup_slot TEXT,
        status TEXT NOT NULL DEFAULT 'pending_review'
            CHECK(status IN ('pending_review', 'awaiting_handover', 'recovered', 'rejected')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """

    index_sql = """
    CREATE INDEX IF NOT EXISTS idx_items_type_status ON items(type, status);
    CREATE INDEX IF NOT EXISTS idx_items_location ON items(location);
    CREATE INDEX IF NOT EXISTS idx_items_created_at ON items(created_at);
    CREATE INDEX IF NOT EXISTS idx_matches_pair ON matches(lost_id, found_id);
    CREATE INDEX IF NOT EXISTS idx_matches_score ON matches(score DESC);
    CREATE INDEX IF NOT EXISTS idx_verifications_match ON verifications(match_id);
    CREATE INDEX IF NOT EXISTS idx_notifications_email_created ON notifications(to_email, created_at);
    CREATE INDEX IF NOT EXISTS idx_agent_log_match ON agent_log(match_id);
    CREATE INDEX IF NOT EXISTS idx_recovery_match_status ON recovery_requests(match_id, status);
    """
    with _db_session(db_path) as conn:
        conn.executescript(schema_sql)
        _ensure_column(conn, "verifications", "ai_recommendation", "TEXT")
        _ensure_column(conn, "verifications", "reviewed_by", "TEXT")
        _ensure_column(conn, "verifications", "review_notes", "TEXT")
        conn.executescript(index_sql)


def _validate_table(table: str) -> None:
    if table not in _TABLE_COLUMNS:
        raise ValueError(f"Unknown table '{table}'.")


def _normalize_payload(table: str, data: dict[str, Any]) -> dict[str, Any]:
    _validate_table(table)
    allowed = _TABLE_COLUMNS[table]
    unknown = set(data.keys()) - allowed
    if unknown:
        raise ValueError(f"Unknown columns for '{table}': {sorted(unknown)}")

    normalized: dict[str, Any] = {}
    for key, value in data.items():
        if key in _JSON_FIELDS and value is not None and not isinstance(value, str):
            normalized[key] = json.dumps(value)
        else:
            normalized[key] = value
    return normalized


def _insert_row(table: str, data: dict[str, Any], db_path: str | None = None) -> int:
    payload = _normalize_payload(table, data)
    now_iso = _utc_now_iso()
    if "created_at" in _TABLE_COLUMNS[table] and not payload.get("created_at"):
        payload["created_at"] = now_iso
    if "updated_at" in _TABLE_COLUMNS[table] and not payload.get("updated_at"):
        payload["updated_at"] = now_iso
    if not payload:
        raise ValueError(f"Cannot insert empty row into '{table}'.")

    columns = ", ".join(payload.keys())
    placeholders = ", ".join("?" for _ in payload)
    sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
    with _db_session(db_path) as conn:
        cursor = conn.execute(sql, list(payload.values()))
        return int(cursor.lastrowid)


def _get_row(table: str, row_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    _validate_table(table)
    sql = f"SELECT * FROM {table} WHERE id = ?"
    with _db_session(db_path) as conn:
        row = conn.execute(sql, (row_id,)).fetchone()
        return dict(row) if row is not None else None


def _list_rows(
    table: str,
    filters: dict[str, Any] | None = None,
    order_by: str = "id DESC",
    limit: int | None = None,
    offset: int = 0,
    columns: str = "*",
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    _validate_table(table)
    allowed = _TABLE_COLUMNS[table] | {"id"}
    clauses: list[str] = []
    params: list[Any] = []
    for key, value in (filters or {}).items():
        if value is None:
            continue
        if key not in allowed:
            raise ValueError(f"Unknown filter column '{key}' for '{table}'.")
        clauses.append(f"{key} = ?")
        params.append(value)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit_sql = ""
    if limit is not None:
        limit_sql = " LIMIT ? OFFSET ?"
        params.extend([max(0, int(limit)), max(0, int(offset))])

    sql = f"SELECT {columns} FROM {table} {where_sql} ORDER BY {order_by}{limit_sql}"
    with _db_session(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def _update_row(
    table: str,
    row_id: int,
    updates: dict[str, Any],
    db_path: str | None = None,
) -> bool:
    payload = _normalize_payload(table, updates)
    if "updated_at" in _TABLE_COLUMNS[table] and "updated_at" not in payload:
        payload["updated_at"] = _utc_now_iso()
    if not payload:
        return False

    assignments = ", ".join(f"{col} = ?" for col in payload.keys())
    sql = f"UPDATE {table} SET {assignments} WHERE id = ?"
    with _db_session(db_path) as conn:
        cursor = conn.execute(sql, [*payload.values(), row_id])
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# items helpers
# ---------------------------------------------------------------------------

def insert_item(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert a lost or found item and return its row id."""
    return _insert_row("items", data, db_path=db_path)


def get_item(item_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single item by id."""
    return _get_row("items", item_id, db_path=db_path)


def get_items(
    item_type: str | None = None,
    status: str | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List items optionally filtered by type ('lost'|'found') and status."""
    return _list_rows("items", {"type": item_type, "status": status}, db_path=db_path)


def get_items_summary(
    *,
    item_type: str | None = None,
    status: str | None = None,
    location: str | None = None,
    search_query: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch paginated item summaries excluding heavy embeddings and secret hidden_detail."""
    clauses: list[str] = []
    params: list[Any] = []
    if item_type:
        clauses.append("type = ?")
        params.append(item_type)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if location:
        clauses.append("location = ?")
        params.append(location)
    if search_query and search_query.strip():
        like = f"%{search_query.strip().lower()}%"
        clauses.append(
            "("
            "LOWER(COALESCE(category, '')) LIKE ? OR "
            "LOWER(COALESCE(color, '')) LIKE ? OR "
            "LOWER(COALESCE(brand, '')) LIKE ? OR "
            "LOWER(COALESCE(description, '')) LIKE ? OR "
            "LOWER(COALESCE(location, '')) LIKE ? OR "
            "LOWER(COALESCE(features, '')) LIKE ?"
            ")"
        )
        params.extend([like] * 6)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit_sql = ""
    if limit is not None:
        limit_sql = " LIMIT ? OFFSET ?"
        params.extend([max(0, int(limit)), max(0, int(offset))])

    sql = f"SELECT {_SUMMARY_ITEM_COLUMNS} FROM items {where_sql} ORDER BY id DESC{limit_sql}"
    with _db_session(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def get_items_count(
    *,
    item_type: str | None = None,
    status: str | None = None,
    location: str | None = None,
    search_query: str | None = None,
    db_path: str | None = None,
) -> int:
    """Count items matching optional filters without loading row payloads."""
    clauses: list[str] = []
    params: list[Any] = []
    if item_type:
        clauses.append("type = ?")
        params.append(item_type)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if location:
        clauses.append("location = ?")
        params.append(location)
    if search_query and search_query.strip():
        like = f"%{search_query.strip().lower()}%"
        clauses.append(
            "("
            "LOWER(COALESCE(category, '')) LIKE ? OR "
            "LOWER(COALESCE(color, '')) LIKE ? OR "
            "LOWER(COALESCE(brand, '')) LIKE ? OR "
            "LOWER(COALESCE(description, '')) LIKE ? OR "
            "LOWER(COALESCE(location, '')) LIKE ? OR "
            "LOWER(COALESCE(features, '')) LIKE ?"
            ")"
        )
        params.extend([like] * 6)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT COUNT(*) AS cnt FROM items {where_sql}"
    with _db_session(db_path) as conn:
        row = conn.execute(sql, params).fetchone()
        return int(row["cnt"]) if row else 0


def update_item(item_id: int, updates: dict[str, Any], db_path: str | None = None) -> bool:
    """Update fields on an item row."""
    return _update_row("items", item_id, updates, db_path=db_path)


# ---------------------------------------------------------------------------
# matches helpers
# ---------------------------------------------------------------------------

def insert_match(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert a candidate match between a lost and found item."""
    return _insert_row("matches", data, db_path=db_path)


def get_match(match_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single match by id."""
    return _get_row("matches", match_id, db_path=db_path)


def get_matches(
    status: str | None = None,
    lost_id: int | None = None,
    found_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List matches optionally filtered by status, lost_id, or found_id."""
    return _list_rows(
        "matches",
        {"status": status, "lost_id": lost_id, "found_id": found_id},
        order_by="score DESC, id DESC",
        limit=limit,
        offset=offset,
        db_path=db_path,
    )


def update_match(match_id: int, updates: dict[str, Any], db_path: str | None = None) -> bool:
    """Update fields on a match row."""
    return _update_row("matches", match_id, updates, db_path=db_path)


# ---------------------------------------------------------------------------
# verifications helpers
# ---------------------------------------------------------------------------

def insert_verification(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert an ownership verification record for a match."""
    return _insert_row("verifications", data, db_path=db_path)


def get_verification(verification_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single verification record by id."""
    return _get_row("verifications", verification_id, db_path=db_path)


def get_verification_by_match(match_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch the latest verification record for a given match_id."""
    rows = _list_rows("verifications", {"match_id": match_id}, db_path=db_path)
    return rows[0] if rows else None


def get_verifications(
    verdict: str | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List verification records optionally filtered by verdict."""
    return _list_rows("verifications", {"verdict": verdict}, db_path=db_path)


def update_verification(
    verification_id: int,
    updates: dict[str, Any],
    db_path: str | None = None,
) -> bool:
    """Update fields on a verification row."""
    return _update_row("verifications", verification_id, updates, db_path=db_path)


# ---------------------------------------------------------------------------
# recovery_requests helpers
# ---------------------------------------------------------------------------

def insert_recovery_request(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert a human-reviewed recovery and dual-confirmation handover record."""
    return _insert_row("recovery_requests", data, db_path=db_path)


def get_recovery_request(request_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single recovery request by id."""
    return _get_row("recovery_requests", request_id, db_path=db_path)


def get_recovery_request_by_match(match_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch recovery request associated with a match_id."""
    rows = _list_rows("recovery_requests", {"match_id": match_id}, db_path=db_path)
    return rows[0] if rows else None


def get_recovery_requests(
    status: str | None = None,
    review_status: str | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List recovery requests optionally filtered by status or review_status."""
    return _list_rows(
        "recovery_requests",
        {"status": status, "review_status": review_status},
        db_path=db_path,
    )


def update_recovery_request(
    request_id: int,
    updates: dict[str, Any],
    db_path: str | None = None,
) -> bool:
    """Update fields on a recovery request row."""
    return _update_row("recovery_requests", request_id, updates, db_path=db_path)


# ---------------------------------------------------------------------------
# notifications helpers
# ---------------------------------------------------------------------------

def insert_notification(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert a mocked email notification record."""
    return _insert_row("notifications", data, db_path=db_path)


def get_notification(notification_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single notification by id."""
    return _get_row("notifications", notification_id, db_path=db_path)


def get_notifications(
    to_email: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List notifications optionally filtered by recipient email."""
    return _list_rows(
        "notifications",
        {"to_email": to_email},
        limit=limit,
        offset=offset,
        db_path=db_path,
    )


def update_notification(
    notification_id: int,
    updates: dict[str, Any],
    db_path: str | None = None,
) -> bool:
    """Update fields on a notification row."""
    return _update_row("notifications", notification_id, updates, db_path=db_path)


# ---------------------------------------------------------------------------
# agent_log helpers
# ---------------------------------------------------------------------------

def insert_agent_log(data: dict[str, Any], db_path: str | None = None) -> int:
    """Insert an agent execution step log entry."""
    return _insert_row("agent_log", data, db_path=db_path)


def get_agent_log(log_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single agent log entry by id."""
    return _get_row("agent_log", log_id, db_path=db_path)


def get_agent_logs(
    match_id: int | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """List agent log entries optionally filtered by match_id."""
    return _list_rows("agent_log", {"match_id": match_id}, order_by="id ASC", db_path=db_path)


def update_agent_log(
    log_id: int,
    updates: dict[str, Any],
    db_path: str | None = None,
) -> bool:
    """Update fields on an agent log row."""
    return _update_row("agent_log", log_id, updates, db_path=db_path)


def reset_db(db_path: str | None = None) -> None:
    """Clear all rows across application tables and reset autoincrement sequences."""
    init_db(db_path=db_path)
    with _db_session(db_path) as conn:
        for table in (
            "recovery_requests",
            "agent_log",
            "verifications",
            "notifications",
            "matches",
            "items",
        ):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence")
