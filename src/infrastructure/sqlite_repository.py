"""SQLite-репозиторий пользователей, альтернатив, профилей и событий."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from src.domain.events import DomainEvent


class SQLiteRepository:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS alternatives(
                id INTEGER PRIMARY KEY AUTOINCREMENT, model TEXT NOT NULL, cpu TEXT NOT NULL,
                price_rub REAL NOT NULL, cpu_mark REAL NOT NULL, ram_gb REAL NOT NULL,
                ssd_gb REAL NOT NULL, battery_wh REAL NOT NULL, weight_kg REAL NOT NULL,
                screen_score REAL NOT NULL, spec_source TEXT NOT NULL DEFAULT '', cpu_source TEXT NOT NULL DEFAULT '')""")
            db.execute("CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','user')))" )
            db.execute("CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username), expires_at INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS preferences(username TEXT PRIMARY KEY REFERENCES users(username), payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS domain_events(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, payload TEXT NOT NULL, occurred_at TEXT NOT NULL)")

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def count_users(self) -> int:
        with closing(self._connect()) as db:
            return db.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def create_user(self, username: str, salt: str, password_hash: str, role: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO users(username,salt,password_hash,role) VALUES(?,?,?,?)", (username,salt,password_hash,role))
        self.append_event(DomainEvent.create("UserCreated", {"username": username, "role": role}))

    def get_user(self, username: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT username,salt,password_hash,role FROM users WHERE username=?", (username,)).fetchone()
        return dict(row) if row else None

    def create_session(self, token_hash: str, username: str, expires_at: int) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO sessions(token_hash,username,expires_at) VALUES(?,?,?)", (token_hash,username,expires_at))

    def session_user(self, token_hash: str, now: int) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT u.username,u.role FROM sessions s JOIN users u ON u.username=s.username WHERE s.token_hash=? AND s.expires_at>?", (token_hash,now)).fetchone()
        return dict(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))

    def list_alternatives(self) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM alternatives ORDER BY id").fetchall()
        return [dict(row) for row in rows]

    def add_alternative(self, payload: dict) -> int:
        with closing(self._connect()) as db, db:
            columns = ("model", "cpu", "price_rub", "cpu_mark", "ram_gb", "ssd_gb", "battery_wh", "weight_kg", "screen_score", "spec_source", "cpu_source")
            cursor = db.execute(f"INSERT INTO alternatives({','.join(columns)}) VALUES({','.join('?' for _ in columns)})", tuple(payload[key] for key in columns))
            return int(cursor.lastrowid)

    def update_alternative(self, alternative_id: int, payload: dict) -> bool:
        with closing(self._connect()) as db, db:
            columns = ("model", "cpu", "price_rub", "cpu_mark", "ram_gb", "ssd_gb", "battery_wh", "weight_kg", "screen_score", "spec_source", "cpu_source")
            assignments = ",".join(f"{key}=?" for key in columns)
            cursor = db.execute(f"UPDATE alternatives SET {assignments} WHERE id=?", (*[payload[key] for key in columns], alternative_id))
            return cursor.rowcount > 0

    def delete_alternative(self, alternative_id: int) -> bool:
        with closing(self._connect()) as db, db:
            cursor = db.execute("DELETE FROM alternatives WHERE id=?", (alternative_id,))
            return cursor.rowcount > 0

    def seed_alternatives(self, rows: list[dict]) -> None:
        with closing(self._connect()) as db, db:
            if db.execute("SELECT COUNT(*) FROM alternatives").fetchone()[0] == 0:
                columns = ("model", "cpu", "price_rub", "cpu_mark", "ram_gb", "ssd_gb", "battery_wh", "weight_kg", "screen_score", "spec_source", "cpu_source")
                sql = f"INSERT INTO alternatives({','.join(columns)}) VALUES({','.join('?' for _ in columns)})"
                db.executemany(sql, [tuple(row[key] for key in columns) for row in rows])

    def save_profile(self, username: str, payload: dict) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO preferences(username,payload) VALUES(?,?) ON CONFLICT(username) DO UPDATE SET payload=excluded.payload", (username,json.dumps(payload,ensure_ascii=False)))

    def load_profile(self, username: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM preferences WHERE username=?", (username,)).fetchone()
        return json.loads(row[0]) if row else None

    def append_event(self, event: DomainEvent) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO domain_events(name,payload,occurred_at) VALUES(?,?,?)", (event.name,json.dumps(event.payload,ensure_ascii=False),event.occurred_at))

    def recent_events(self, limit: int = 20) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT name,payload,occurred_at FROM domain_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"name": r["name"],"payload":json.loads(r["payload"]),"occurred_at":r["occurred_at"]} for r in rows]
