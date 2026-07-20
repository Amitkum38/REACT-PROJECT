from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Optional

DB_PATH = os.path.join(
    os.environ.get(
        "DATA_DIR",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"),
    ),
    "downloads.db",
)


DEFAULT_MASTER_ID = os.environ.get("DDG_MASTER_ID", "Amit")
DEFAULT_MASTER_PASSWORD = os.environ.get("DDG_MASTER_PASSWORD", "Advik@#224")
DEFAULT_MASTER_NAME = os.environ.get("DDG_MASTER_NAME", "Amit")

SESSION_HOURS = 24 * 7


def _ensure_dir() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def _conn():
    _ensure_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return secrets.compare_digest(check.hex(), digest)


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                role TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)")

    _seed_master()


def _seed_master() -> None:
    now = datetime.utcnow().isoformat() + "Z"
    with _conn() as conn:
        row = conn.execute(
            "SELECT user_id FROM users WHERE role = 'master' LIMIT 1"
        ).fetchone()
        if row:
            return
        conn.execute(
            """
            INSERT INTO users (user_id, password_hash, name, role, created_at, updated_at)
            VALUES (?, ?, ?, 'master', ?, ?)
            """,
            (
                DEFAULT_MASTER_ID,
                hash_password(DEFAULT_MASTER_PASSWORD),
                DEFAULT_MASTER_NAME,
                now,
                now,
            ),
        )


def _user_public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "userId": row["user_id"],
        "name": row["name"] or "",
        "role": row["role"],
    }


def authenticate(user_id: str, password: str) -> Optional[dict[str, Any]]:
    uid = (user_id or "").strip()
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not row or not verify_password(password or "", row["password_hash"]):
            return None
        token = secrets.token_urlsafe(32)
        expires = (datetime.utcnow() + timedelta(hours=SESSION_HOURS)).isoformat() + "Z"
        conn.execute(
            "INSERT INTO sessions (token, user_id, role, name, expires_at) VALUES (?, ?, ?, ?, ?)",
            (token, row["user_id"], row["role"], row["name"] or "", expires),
        )
        return {
            "token": token,
            "role": row["role"],
            "userId": row["user_id"],
            "name": row["name"] or "",
        }


def get_session(token: Optional[str]) -> Optional[dict[str, Any]]:
    if not token:
        return None
    now = datetime.utcnow().isoformat() + "Z"
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < now:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        return {
            "token": row["token"],
            "role": row["role"],
            "userId": row["user_id"],
            "name": row["name"] or "",
        }


def logout(token: Optional[str]) -> None:
    if not token:
        return
    with _conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def list_users() -> list[dict[str, Any]]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT user_id, name, role FROM users WHERE role = 'user' ORDER BY created_at ASC"
        ).fetchall()
        return [_user_public(r) for r in rows]


def create_user(user_id: str, password: str, name: str = "") -> dict[str, Any]:
    uid = (user_id or "").strip()
    passwd = password or ""
    display = (name or "").strip()
    if not uid:
        raise ValueError("User ID is required.")
    if len(passwd) < 4:
        raise ValueError("Password must be at least 4 characters.")

    now = datetime.utcnow().isoformat() + "Z"
    with _conn() as conn:
        existing = conn.execute(
            "SELECT user_id FROM users WHERE user_id = ?", (uid,)
        ).fetchone()
        if existing:
            raise ValueError("User ID already exists.")
        conn.execute(
            """
            INSERT INTO users (user_id, password_hash, name, role, created_at, updated_at)
            VALUES (?, ?, ?, 'user', ?, ?)
            """,
            (uid, hash_password(passwd), display, now, now),
        )
    return {"userId": uid, "name": display, "role": "user"}


def update_user(user_id: str, password: str = "", name: str = "") -> dict[str, Any]:
    uid = (user_id or "").strip()
    passwd = password or ""
    display = (name or "").strip()
    if not uid:
        raise ValueError("User ID is required.")
    if passwd and len(passwd) < 4:
        raise ValueError("Password must be at least 4 characters.")

    now = datetime.utcnow().isoformat() + "Z"
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ? AND role = 'user'", (uid,)
        ).fetchone()
        if not row:
            raise ValueError("User not found.")

        if passwd:
            conn.execute(
                "UPDATE users SET name = ?, password_hash = ?, updated_at = ? WHERE user_id = ?",
                (display, hash_password(passwd), now, uid),
            )
        else:
            conn.execute(
                "UPDATE users SET name = ?, updated_at = ? WHERE user_id = ?",
                (display, now, uid),
            )
        # keep session display names in sync
        conn.execute("UPDATE sessions SET name = ? WHERE user_id = ?", (display, uid))

    return {"userId": uid, "name": display, "role": "user"}


def delete_user(user_id: str) -> None:
    uid = (user_id or "").strip()
    if not uid:
        raise ValueError("User ID is required.")

    with _conn() as conn:
        row = conn.execute(
            "SELECT user_id, role FROM users WHERE user_id = ?", (uid,)
        ).fetchone()
        if not row:
            raise ValueError("User not found.")
        if row["role"] == "master":
            raise ValueError("Master account cannot be deleted.")

        conn.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM users WHERE user_id = ?", (uid,))
