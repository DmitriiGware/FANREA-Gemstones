from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class User:
    tg_id: int
    username: str | None
    full_name: str
    phone: str
    email: str


class Database:
    """SQLite storage for registered bot users only."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS events;
                DROP TABLE IF EXISTS orders;

                CREATE TABLE IF NOT EXISTS users (
                    tg_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT NOT NULL,
                    consent_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def upsert_user(
        self,
        tg_id: int,
        username: str | None,
        full_name: str,
        phone: str,
        email: str,
    ) -> None:
        timestamp = now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    tg_id, username, full_name, phone, email,
                    consent_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    username=excluded.username,
                    full_name=excluded.full_name,
                    phone=excluded.phone,
                    email=excluded.email,
                    updated_at=excluded.updated_at
                """,
                (
                    tg_id,
                    username,
                    full_name,
                    phone,
                    email,
                    timestamp,
                    timestamp,
                    timestamp,
                ),
            )

    def get_user(self, tg_id: int) -> User | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE tg_id = ?",
                (tg_id,),
            ).fetchone()
        if not row:
            return None
        return User(
            tg_id=row["tg_id"],
            username=row["username"],
            full_name=row["full_name"],
            phone=row["phone"],
            email=row["email"],
        )
