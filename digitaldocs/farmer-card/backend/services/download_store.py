from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Optional

DB_PATH = os.path.join(
    os.environ.get(
        "DATA_DIR",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"),
    ),
    "downloads.db",
)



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


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS farmer_downloads (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                scheme TEXT NOT NULL DEFAULT 'mera-kisan',
                format TEXT NOT NULL,
                day TEXT NOT NULL,
                created_at TEXT NOT NULL,
                farmer_name TEXT NOT NULL DEFAULT '',
                farmer_id TEXT NOT NULL DEFAULT '',
                mobile TEXT NOT NULL DEFAULT '',
                village TEXT NOT NULL DEFAULT '',
                farmer_data TEXT NOT NULL DEFAULT '{}',
                photo_base64 TEXT
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_downloads_user_day ON farmer_downloads(user_id, day)"
        )


def _row_to_dict(row: sqlite3.Row, include_payload: bool = True) -> dict[str, Any]:
    data = {
        "id": row["id"],
        "userId": row["user_id"],
        "scheme": row["scheme"],
        "format": row["format"],
        "date": row["day"],
        "createdAt": row["created_at"],
        "farmerName": row["farmer_name"],
        "farmerId": row["farmer_id"],
        "mobile": row["mobile"],
        "village": row["village"],
    }
    if include_payload:
        try:
            data["farmerData"] = json.loads(row["farmer_data"] or "{}")
        except json.JSONDecodeError:
            data["farmerData"] = {}
        data["photoBase64"] = row["photo_base64"]
    return data


def save_download(
    *,
    user_id: str,
    format: str,
    farmer_data: dict[str, Any],
    photo_base64: Optional[str] = None,
    scheme: str = "mera-kisan",
) -> dict[str, Any]:
    init_db()
    record_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat() + "Z"
    day = date.today().isoformat()
    farmer_name = str(farmer_data.get("name") or "Unknown")
    farmer_id = str(farmer_data.get("farmer_id") or "")
    mobile = str(farmer_data.get("mobile") or "")
    village = str(farmer_data.get("village") or "")

    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO farmer_downloads (
                id, user_id, scheme, format, day, created_at,
                farmer_name, farmer_id, mobile, village, farmer_data, photo_base64
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                str(user_id),
                scheme,
                format,
                day,
                now,
                farmer_name,
                farmer_id,
                mobile,
                village,
                json.dumps(farmer_data or {}),
                photo_base64,
            ),
        )

    return {
        "id": record_id,
        "userId": str(user_id),
        "scheme": scheme,
        "format": format,
        "date": day,
        "createdAt": now,
        "farmerName": farmer_name,
        "farmerId": farmer_id,
        "mobile": mobile,
        "village": village,
        "farmerData": farmer_data or {},
        "photoBase64": photo_base64,
    }


def list_downloads(
    user_id: str,
    *,
    day: Optional[str] = None,
    limit: int = 200,
    include_payload: bool = False,
) -> list[dict[str, Any]]:
    init_db()
    with _conn() as conn:
        if day:
            rows = conn.execute(
                """
                SELECT * FROM farmer_downloads
                WHERE user_id = ? AND day = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (str(user_id), day, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM farmer_downloads
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (str(user_id), limit),
            ).fetchall()
    return [_row_to_dict(r, include_payload=include_payload) for r in rows]


def get_download(record_id: str) -> Optional[dict[str, Any]]:
    init_db()
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM farmer_downloads WHERE id = ?",
            (record_id,),
        ).fetchone()
    if not row:
        return None
    return _row_to_dict(row, include_payload=True)


def daily_summary(user_id: str, days: int = 7) -> list[dict[str, Any]]:
    init_db()
    days = max(1, min(int(days or 7), 90))
    out: list[dict[str, Any]] = []
    today = date.today()

    with _conn() as conn:
        for i in range(days):
            d = today - timedelta(days=i)
            key = d.isoformat()
            rows = conn.execute(
                """
                SELECT farmer_id, farmer_name FROM farmer_downloads
                WHERE user_id = ? AND day = ?
                """,
                (str(user_id), key),
            ).fetchall()
            unique = {
                f"{(r['farmer_id'] or '').lower()}|{(r['farmer_name'] or '').lower()}"
                for r in rows
            }
            label = "Today" if i == 0 else d.strftime("%a %d %b")
            out.append(
                {
                    "date": key,
                    "label": label,
                    "downloads": len(rows),
                    "farmers": len(unique),
                }
            )
    return out


def today_stats(user_id: str) -> dict[str, Any]:
    day = date.today().isoformat()
    records = list_downloads(user_id, day=day, include_payload=False)
    unique = {
        f"{(r.get('farmerId') or '').lower()}|{(r.get('farmerName') or '').lower()}"
        for r in records
    }
    return {
        "downloads": len(records),
        "farmers": len(unique),
        "records": records,
        "date": day,
    }
