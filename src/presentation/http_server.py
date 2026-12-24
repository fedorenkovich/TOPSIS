"""HTTP API, простая сессионная авторизация и локальная веб-страница."""

import csv
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from src.application.ranking_service import RankingService
from src.domain.criteria import CRITERIA, DEFAULT_WEIGHTS
from src.domain.entities import PreferenceProfile
from src.infrastructure.sqlite_repository import SQLiteRepository

COOKIE_NAME = "topsis_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
PBKDF2_ROUNDS = 310_000


class ServiceHandler(BaseHTTPRequestHandler):
    service: RankingService
    repository: SQLiteRepository
    web_dir: Path

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000:
            raise ValueError("Размер запроса слишком велик")
        value = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(value, dict):
            raise ValueError("Ожидался JSON-объект")
        return value

    def _send_json(self, payload: object, status: int = 200, extra_headers: dict | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _cookie_token(self) -> str | None:
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        morsel = cookie.get(COOKIE_NAME)
        return morsel.value if morsel else None

    def _current_user(self) -> dict | None:
        token = self._cookie_token()
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return self.repository.session_user(token_hash, int(time.time()))

    def _require_user(self) -> dict | None:
        user = self._current_user()
        if not user:
            self._send_json({"error": "Войдите в систему"}, 401)
        return user

    def _require_admin(self) -> dict | None:
        user = self._require_user()
        if user and user["role"] != "admin":
            self._send_json({"error": "Операция доступна только администратору"}, 403)
            return None
        return user

    def _set_session(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        self.repository.create_session(hashlib.sha256(token.encode()).hexdigest(), username, int(time.time()) + SESSION_SECONDS)
        return f"{COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={SESSION_SECONDS}"

    def _authenticate(self, body: dict, role: str | None = None) -> None:
        username = str(body.get("username", "")).strip()
        password = body.get("password", "")
        if not username or len(username) > 40 or not isinstance(password, str):
            raise ValueError("Укажите имя пользователя и пароль")
        user = self.repository.get_user(username)
        if role is None:
            if not user:
                self._send_json({"error": "Неверное имя пользователя или пароль"}, 401)
                return
            candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(user["salt"]), PBKDF2_ROUNDS).hex()
            if not hmac.compare_digest(candidate, user["password_hash"]):
                self._send_json({"error": "Неверное имя пользователя или пароль"}, 401)
                return
            assigned_role = user["role"]
        else:
            if len(password) < 8:
                raise ValueError("Пароль должен содержать не менее 8 символов")
            if user:
                raise ValueError("Это имя пользователя уже занято")
            assigned_role = role
        if role is not None:
            salt = secrets.token_bytes(16)
            password_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS).hex()
            self.repository.create_user(username, salt.hex(), password_hash, assigned_role)
        self._send_json({"username": username, "role": assigned_role}, extra_headers={"Set-Cookie": self._set_session(username)})

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/" or path == "/index.html":
            body = (self.web_dir / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/status":
            self._send_json({"needs_admin_setup": self.repository.count_users() == 0})
        elif path == "/api/me":
            self._send_json({"user": self._current_user()})
        elif path == "/api/catalog":
            user = self._require_user()
            if user:
                self._send_json({"criteria": [{"key": key, "label": label, "impact": impact} for key,label,impact in CRITERIA], "laptops": self.service.catalog()})
        elif path == "/api/profile":
            user = self._require_user()
            if user:
                profile = self.repository.load_profile(user["username"])
                self._send_json(profile or {"min_price": 60000, "max_price": 120000, "weights": DEFAULT_WEIGHTS})
        elif path == "/api/events":
            if self._require_admin():
                self._send_json(self.repository.recent_events())
        else:
            self._send_json({"error": "Маршрут не найден"}, 404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = self._json_body()
            if path == "/api/setup":
                if self.repository.count_users() != 0:
                    self._send_json({"error": "Первичная настройка администратора уже выполнена"}, 409)
                else:
                    self._authenticate(body, role="admin")
            elif path == "/api/register":
                if self.repository.count_users() == 0:
                    self._send_json({"error": "Сначала создайте администратора"}, 409)
                else:
                    self._authenticate(body, role="user")
            elif path == "/api/login":
                self._authenticate(body)
            elif path == "/api/logout":
                token = self._cookie_token()
                if token:
                    self.repository.delete_session(hashlib.sha256(token.encode()).hexdigest())
                self._send_json({"ok": True}, extra_headers={"Set-Cookie": f"{COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"})
            elif path == "/api/rank":
                user = self._require_user()
                if user:
                    profile = PreferenceProfile(float(body["min_price"]), float(body["max_price"]), {str(k):float(v) for k,v in body["weights"].items()})
                    ranking = self.service.rank(profile, user["username"])
                    self._send_json([{"rank": item.rank, "score": item.closeness, **self.service._laptop_dict(item.laptop)} for item in ranking])
            elif path == "/api/profile":
                user = self._require_user()
                if user:
                    profile = PreferenceProfile(float(body["min_price"]), float(body["max_price"]), {str(k):float(v) for k,v in body["weights"].items()})
                    self.service.save_preferences(profile, user["username"])
                    self._send_json({"ok": True})
            elif path == "/api/catalog":
                if self._require_admin():
                    alternative_id = self.service.save_alternative(body)
                    self._send_json({"id": alternative_id}, 201)
            else:
                self._send_json({"error": "Маршрут не найден"}, 404)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            self._send_json({"error": str(error)}, 400)
        except sqlite3.IntegrityError:
            self._send_json({"error": "Такое имя пользователя уже зарегистрировано"}, 409)

    def do_PUT(self) -> None:
        path = urlparse(self.path).path
        if not path.startswith("/api/catalog/"):
            self._send_json({"error": "Маршрут не найден"}, 404)
            return
        if not self._require_admin():
            return
        try:
            alternative_id = int(path.rsplit("/", 1)[1])
            self.service.save_alternative(self._json_body(), alternative_id)
            self._send_json({"ok": True})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            self._send_json({"error": str(error)}, 400)

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        if not path.startswith("/api/catalog/"):
            self._send_json({"error": "Маршрут не найден"}, 404)
            return
        if not self._require_admin():
            return
        try:
            self.service.delete_alternative(int(path.rsplit("/", 1)[1]))
            self._send_json({"ok": True})
        except ValueError as error:
            self._send_json({"error": str(error)}, 404)

    def log_message(self, format: str, *args) -> None:
        print(f"[HTTP] {self.address_string()} - {format % args}")


def serve(project_dir: Path, host: str = "127.0.0.1", port: int = 8000) -> None:
    repository = SQLiteRepository(project_dir / "data" / "topsis.db")
    csv_path = project_dir / "data" / "laptops.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    repository.seed_alternatives(rows)
    ServiceHandler.repository = repository
    ServiceHandler.service = RankingService(repository)
    ServiceHandler.web_dir = project_dir / "web"
    server = ThreadingHTTPServer((host, port), ServiceHandler)
    # Keep console output ASCII so startup also works with legacy Windows code pages.
    print(f"Server started at http://{host}:{port} (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
    finally:
        server.server_close()
