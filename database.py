# -*- coding: utf-8 -*-

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


DB_PATH = Path("users.db")


@dataclass
class User:
    id: int
    full_name: str
    login: str
    password_hash: str
    role: str
    department: str
    position: str
    registered_at: str
    last_login: str | None
    is_active: int


class Database:
    def __init__(self, path: Path | str = DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self):
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    login TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
                    department TEXT NOT NULL DEFAULT '',
                    position TEXT NOT NULL DEFAULT '',
                    registered_at TEXT NOT NULL,
                    last_login TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            conn.commit()

    def row_to_user(self, row):
        if row is None:
            return None
        return User(
            id=row["id"],
            full_name=row["full_name"],
            login=row["login"],
            password_hash=row["password_hash"],
            role=row["role"],
            department=row["department"],
            position=row["position"],
            registered_at=row["registered_at"],
            last_login=row["last_login"],
            is_active=row["is_active"],
        )

    def list_users(self):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM users ORDER BY role, full_name COLLATE NOCASE"
            ).fetchall()
        return [self.row_to_user(row) for row in rows]

    def get_user_by_login(self, login):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE login = ?", (login,)).fetchone()
        return self.row_to_user(row)

    def create_user(self, data):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (
                    full_name, login, password_hash, role,
                    department, position, registered_at, is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["full_name"],
                    data["login"],
                    data["password_hash"],
                    data["role"],
                    data.get("department", ""),
                    data.get("position", ""),
                    now,
                    int(data.get("is_active", 1)),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def update_user(self, login, data):
        allowed = ["full_name", "password_hash", "role", "department", "position", "is_active"]
        fields = [key for key in allowed if key in data]
        if not fields:
            return

        assignments = ", ".join(f"{field} = ?" for field in fields)
        values = [data[field] for field in fields]
        values.append(login)

        with self.connect() as conn:
            conn.execute(f"UPDATE users SET {assignments} WHERE login = ?", values)
            conn.commit()

    def delete_user(self, login):
        with self.connect() as conn:
            conn.execute("DELETE FROM users WHERE login = ?", (login,))
            conn.commit()

    def set_last_login(self, login):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            conn.execute("UPDATE users SET last_login = ? WHERE login = ?", (now, login))
            conn.commit()
        return now
