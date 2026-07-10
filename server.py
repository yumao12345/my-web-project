from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import random
import re
import os
import secrets
import shutil
import socket
import sqlite3
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from http import cookies
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PORT = int(os.environ.get("QIMAO_PORT") or os.environ.get("PORT", "8765"))
ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("QIMAO_DATA_DIR", ROOT / "data"))
DB_PATH = Path(os.environ.get("QIMAO_DB_PATH", DATA_DIR / "qimao_ip_platform.sqlite3"))
UPLOAD_DIR = Path(os.environ.get("QIMAO_UPLOAD_DIR", DATA_DIR / "uploads"))
COOKIE_NAME = "qimao_session"
DEMO_COOKIE_NAME = "qimao_demo_access"
SESSION_DAYS = 14
ADMIN_PASSWORD = os.environ.get("QIMAO_ADMIN_PASSWORD", "yumao20260518")
DEMO_ACCESS_CODE = os.environ.get("QIMAO_DEMO_ACCESS_CODE", "").strip()


IP_COLUMNS = [
    ("sourceId", "id", "source_id"),
    ("bookName", "原书名", "book_name"),
    ("lengthType", "篇幅类型", "length_type"),
    ("wordCount", "原书字数", "word_count"),
    ("channel", "频道", "channel"),
    ("tags", "标签", "tags"),
    ("summary", "原书简介", "summary"),
    ("protagonist", "主角名", "protagonist"),
    ("rating2026", "新评级2026", "rating_2026"),
    ("genderVersion", "性转or原书", "gender_version"),
    ("fullTextLink", "全文链接", "full_text_link"),
]

IP_COLUMN_ALIASES = {
    "protagonist": ("原书主角名",),
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def row_id() -> str:
    return uuid.uuid4().hex


def safe_filename(filename: str) -> str:
    cleaned = Path(filename or "upload.bin").name
    cleaned = re.sub(r"[^\w.\-\u4e00-\u9fff]+", "_", cleaned, flags=re.UNICODE).strip("._")
    return cleaned or "upload.bin"


def connect_db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(candidate, digest)


def demo_access_enabled() -> bool:
    return bool(DEMO_ACCESS_CODE)


def demo_access_token() -> str:
    digest = hmac.new(DEMO_ACCESS_CODE.encode("utf-8"), b"qimao-demo-access", hashlib.sha256).hexdigest()
    return digest


def init_db() -> None:
    with connect_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
              id TEXT PRIMARY KEY,
              role TEXT NOT NULL CHECK (role IN ('admin', 'editor', 'writer')),
              username TEXT NOT NULL UNIQUE,
              email TEXT DEFAULT '',
              password_hash TEXT NOT NULL,
              notice TEXT DEFAULT '',
              status TEXT NOT NULL DEFAULT 'active',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
              token TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
              expires_at TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ips (
              id TEXT PRIMARY KEY,
              library_type TEXT NOT NULL DEFAULT 'main',
              source_id TEXT NOT NULL,
              book_name TEXT DEFAULT '',
              length_type TEXT DEFAULT '',
              word_count TEXT DEFAULT '',
              channel TEXT DEFAULT '',
              tags TEXT DEFAULT '',
              summary TEXT DEFAULT '',
              protagonist TEXT DEFAULT '',
              rating_2026 TEXT DEFAULT '',
              gender_version TEXT DEFAULT '',
              full_text_link TEXT DEFAULT '',
              source_link TEXT DEFAULT '',
              imported_by TEXT REFERENCES users(id),
              curator_id TEXT REFERENCES users(id),
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              UNIQUE(library_type, source_id)
            );

            CREATE TABLE IF NOT EXISTS projects (
              id TEXT PRIMARY KEY,
              ip_id TEXT NOT NULL UNIQUE REFERENCES ips(id) ON DELETE CASCADE,
              assigned_editor_id TEXT REFERENCES users(id),
              assigned_writer_id TEXT REFERENCES users(id),
              status TEXT NOT NULL DEFAULT '待分配',
              note TEXT DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS submissions (
              id TEXT PRIMARY KEY,
              ip_id TEXT NOT NULL REFERENCES ips(id) ON DELETE CASCADE,
              writer_id TEXT NOT NULL REFERENCES users(id),
              receiver_id TEXT REFERENCES users(id),
              file_name TEXT NOT NULL,
              file_size INTEGER NOT NULL DEFAULT 0,
              file_path TEXT DEFAULT '',
              note TEXT DEFAULT '',
              status TEXT NOT NULL DEFAULT 'pending',
              self_submission INTEGER NOT NULL DEFAULT 0,
              review_note TEXT DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS status_history (
              id TEXT PRIMARY KEY,
              entity_type TEXT NOT NULL,
              entity_id TEXT NOT NULL,
              status TEXT NOT NULL,
              note TEXT DEFAULT '',
              actor_user_id TEXT REFERENCES users(id),
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS comments (
              id TEXT PRIMARY KEY,
              ip_id TEXT REFERENCES ips(id) ON DELETE CASCADE,
              project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
              submission_id TEXT REFERENCES submissions(id) ON DELETE CASCADE,
              author_user_id TEXT REFERENCES users(id),
              body TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
              title TEXT NOT NULL,
              body TEXT NOT NULL,
              is_read INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
              id TEXT PRIMARY KEY,
              actor_user_id TEXT REFERENCES users(id),
              action TEXT NOT NULL,
              entity_type TEXT NOT NULL,
              entity_id TEXT DEFAULT '',
              detail_json TEXT DEFAULT '{}',
              created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_ips_library ON ips(library_type);
            CREATE INDEX IF NOT EXISTS idx_projects_editor ON projects(assigned_editor_id);
            CREATE INDEX IF NOT EXISTS idx_submissions_writer ON submissions(writer_id);
            CREATE INDEX IF NOT EXISTS idx_submissions_receiver ON submissions(receiver_id);
            CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id, is_read);
            """
        )
        ensure_columns(conn, "submissions", {"file_path": "TEXT DEFAULT ''"})
        ensure_columns(conn, "comments", {"ip_id": "TEXT REFERENCES ips(id) ON DELETE CASCADE"})
        seed_defaults(conn)


def ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def seed_defaults(conn: sqlite3.Connection) -> None:
    stamp = now_iso()
    admin = conn.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1").fetchone()
    if not admin:
        conn.execute(
            """
            INSERT INTO users (id, role, username, email, password_hash, notice, created_at, updated_at)
            VALUES (?, 'admin', 'admin', '', ?, '', ?, ?)
            """,
            (row_id(), hash_password(ADMIN_PASSWORD), stamp, stamp),
        )

    editor = conn.execute("SELECT id FROM users WHERE username = 'editor1'").fetchone()
    if not editor:
        conn.execute(
            """
            INSERT INTO users (id, role, username, email, password_hash, notice, created_at, updated_at)
            VALUES (?, 'editor', 'editor1', 'editor1@example.com', ?, '', ?, ?)
            """,
            (row_id(), hash_password("editor12345"), stamp, stamp),
        )


def row_value(row, key, fallback=""):
    if not row:
        return fallback
    if isinstance(row, dict):
        return row.get(key, fallback)
    return row[key] if key in row.keys() else fallback


def user_public(row) -> dict | None:
    if not row:
        return None
    display_name = row_value(row, "username")
    return {
        "id": row_value(row, "id"),
        "role": row_value(row, "role"),
        "username": row_value(row, "username"),
        "displayName": display_name,
        "email": row_value(row, "email", "") or "",
        "notice": row_value(row, "notice", "") or "",
        "status": row_value(row, "status", "active"),
    }


def audit(conn: sqlite3.Connection, actor_id: str | None, action: str, entity_type: str, entity_id: str = "", detail: dict | None = None) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (id, actor_user_id, action, entity_type, entity_id, detail_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (row_id(), actor_id, action, entity_type, entity_id, json.dumps(detail or {}, ensure_ascii=False), now_iso()),
    )


def create_message(conn: sqlite3.Connection, user_id: str, title: str, body: str) -> None:
    conn.execute(
        """
        INSERT INTO messages (id, user_id, title, body, is_read, created_at)
        VALUES (?, ?, ?, ?, 0, ?)
        """,
        (row_id(), user_id, title, body, now_iso()),
    )


def ensure_project(conn: sqlite3.Connection, ip_id: str) -> sqlite3.Row:
    project = conn.execute("SELECT * FROM projects WHERE ip_id = ?", (ip_id,)).fetchone()
    if project:
        return project
    stamp = now_iso()
    project_id = row_id()
    conn.execute(
        """
        INSERT INTO projects (id, ip_id, status, created_at, updated_at)
        VALUES (?, ?, '待分配', ?, ?)
        """,
        (project_id, ip_id, stamp, stamp),
    )
    return conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()


def normalize_import_row(row: dict) -> dict:
    normalized = {}
    for english, chinese, column in IP_COLUMNS:
        aliases = IP_COLUMN_ALIASES.get(english, ())
        value = row.get(english) or row.get(chinese) or next((row.get(alias) for alias in aliases if row.get(alias)), "")
        normalized[column] = str(value or "").strip()
    return normalized


def parse_link_rows(text: str, delimiter: str) -> list[dict]:
    rows = [split_table_line(line, delimiter) for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line.strip()]
    if len(rows) < 2:
        return []
    headers = rows[0]
    mapped = []
    for values in rows[1:]:
        item = {headers[i]: values[i] if i < len(values) else "" for i in range(len(headers))}
        mapped.append(item)
    return mapped


def upsert_ip(conn: sqlite3.Connection, row: dict, library_type: str, actor_id: str, source_link: str = "", curator_id: str | None = None) -> str | None:
    data = normalize_import_row(row)
    if not data["source_id"]:
        return None
    stamp = now_iso()
    existing = conn.execute(
        "SELECT id FROM ips WHERE library_type = ? AND source_id = ?",
        (library_type, data["source_id"]),
    ).fetchone()

    if existing:
        ip_id = existing["id"]
        conn.execute(
            """
            UPDATE ips SET
              book_name = ?, length_type = ?, word_count = ?, channel = ?, tags = ?,
              summary = ?, protagonist = ?, rating_2026 = ?, gender_version = ?,
              full_text_link = ?, source_link = ?, curator_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data["book_name"],
                data["length_type"],
                data["word_count"],
                data["channel"],
                data["tags"],
                data["summary"],
                data["protagonist"],
                data["rating_2026"],
                data["gender_version"],
                data["full_text_link"],
                source_link or row.get("sourceLink", ""),
                curator_id,
                stamp,
                ip_id,
            ),
        )
    else:
        ip_id = row.get("id") if row.get("id") else row_id()
        conn.execute(
            """
            INSERT INTO ips (
              id, library_type, source_id, book_name, length_type, word_count,
              channel, tags, summary, protagonist, rating_2026, gender_version,
              full_text_link, source_link, imported_by, curator_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ip_id,
                library_type,
                data["source_id"],
                data["book_name"],
                data["length_type"],
                data["word_count"],
                data["channel"],
                data["tags"],
                data["summary"],
                data["protagonist"],
                data["rating_2026"],
                data["gender_version"],
                data["full_text_link"],
                source_link or row.get("sourceLink", ""),
                actor_id,
                curator_id,
                stamp,
                stamp,
            ),
        )
    if library_type == "main":
        ensure_project(conn, ip_id)
    return ip_id


def ip_to_public(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "sourceId": row["source_id"],
        "bookName": row["book_name"],
        "lengthType": row["length_type"],
        "wordCount": row["word_count"],
        "channel": row["channel"],
        "tags": row["tags"],
        "summary": row["summary"],
        "protagonist": row["protagonist"],
        "rating2026": row["rating_2026"],
        "genderVersion": row["gender_version"],
        "fullTextLink": row["full_text_link"],
        "sourceLink": row["source_link"],
        "ownerId": row["assigned_editor_id"] or "",
        "ownerName": row["owner_name"] or "",
        "writerId": row["assigned_writer_id"] or "",
        "writerName": row["writer_name"] or "",
        "projectStatus": row["project_status"] or "待分配",
        "curatorId": row["curator_id"] or "",
        "curatorName": row["curator_name"] or "",
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def submission_public(row: sqlite3.Row) -> dict:
    history = []
    with connect_db() as conn:
        history_rows = conn.execute(
            """
            SELECT h.status, h.note, h.created_at, u.username AS actor_name
            FROM status_history h
            LEFT JOIN users u ON u.id = h.actor_user_id
            WHERE h.entity_type = 'submission' AND h.entity_id = ?
            ORDER BY h.created_at ASC
            """,
            (row["id"],),
        ).fetchall()
        history = [
            {
                "status": item["status"],
                "text": item["note"] or "",
                "createdAt": item["created_at"],
                "actorName": item["actor_name"] or "系统",
            }
            for item in history_rows
        ]
    return {
        "id": row["id"],
        "ipId": row["ip_id"],
        "ipTitle": row["book_name"] or row["source_id"] or "未命名IP",
        "sourceId": row["source_id"],
        "fileName": row["file_name"],
        "fileSize": row["file_size"],
        "fileUrl": f"/api/submissions/{row['id']}/file" if row["file_path"] else "",
        "note": row["note"] or "",
        "writerId": row["writer_id"],
        "writerName": row["writer_name"] or "",
        "writerEmail": row["writer_email"] or "",
        "receiverId": row["receiver_id"] or "",
        "receiverName": row["receiver_name"] or "",
        "selfSubmission": bool(row["self_submission"]),
        "status": row["status"],
        "reviewNote": row["review_note"] or "",
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "reviewHistory": history,
    }


def comment_public(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "ipId": row["ip_id"],
        "submissionId": row["submission_id"] or "",
        "body": row["body"],
        "createdAt": row["created_at"],
        "author": {
            "id": row["author_user_id"] or "",
            "username": row["author_name"] or "系统",
            "role": row["author_role"] or "",
        },
    }


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class QimaoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self.send_json({"ok": True})
            return
        if parsed.path == "/demo-access":
            self.send_demo_access_page()
            return
        if not self.require_demo_access():
            return
        if self.path.startswith("/api/"):
            self.dispatch_api("GET")
            return
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/demo-access":
            self.handle_demo_access()
            return
        if not self.require_demo_access():
            return
        if self.path.startswith("/api/"):
            self.dispatch_api("POST")
            return
        self.send_error(405)

    def do_DELETE(self):
        if not self.require_demo_access():
            return
        if self.path.startswith("/api/"):
            self.dispatch_api("DELETE")
            return
        self.send_error(405)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length == 0:
            return {}
        body = self.rfile.read(length)
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            raise ApiError(400, "请求体不是有效 JSON。")

    def read_multipart_form(self) -> dict:
        content_type = self.headers.get("Content-Type", "")
        match = re.search(r"boundary=(?P<boundary>[^;]+)", content_type)
        if not match:
            raise ApiError(400, "上传请求缺少表单边界。")
        boundary = match.group("boundary").strip().strip('"').encode("utf-8")
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length)
        form: dict[str, object] = {}
        for part in body.split(b"--" + boundary):
            part = part.strip()
            if not part or part == b"--":
                continue
            if part.endswith(b"--"):
                part = part[:-2].strip()
            header_blob, separator, content = part.partition(b"\r\n\r\n")
            if not separator:
                continue
            headers = header_blob.decode("utf-8", "replace")
            content = content[:-2] if content.endswith(b"\r\n") else content
            name_match = re.search(r'name="([^"]+)"', headers)
            if not name_match:
                continue
            name = name_match.group(1)
            filename_match = re.search(r'filename="([^"]*)"', headers)
            if filename_match:
                form[name] = {
                    "filename": filename_match.group(1),
                    "content": content,
                }
            else:
                form[name] = content.decode("utf-8", "replace")
        return form

    def send_json(self, data: dict, status: int = 200, extra_headers: dict | None = None):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def send_csv(self, filename: str, text: str):
        payload = text.encode("utf-8-sig")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_html(self, html: str, status: int = 200, extra_headers: dict | None = None):
        payload = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def has_demo_access(self) -> bool:
        if not demo_access_enabled():
            return True
        raw = self.headers.get("Cookie", "")
        jar = cookies.SimpleCookie(raw)
        token = jar.get(DEMO_COOKIE_NAME).value if DEMO_COOKIE_NAME in jar else ""
        return bool(token) and hmac.compare_digest(token, demo_access_token())

    def require_demo_access(self) -> bool:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not demo_access_enabled():
            return True
        if path in {"/demo-access", "/api/demo-access"}:
            return True
        if self.has_demo_access():
            return True
        if path.startswith("/api/"):
            self.send_json({"ok": False, "error": "请先输入演示访问码。"}, 403)
        else:
            self.send_demo_access_page()
        return False

    def send_demo_access_page(self, error: str = ""):
        error_html = f'<p class="error">{error}</p>' if error else ""
        self.send_html(
            f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>七猫平台演示访问</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #f7f1e8;
      color: #2b2118;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    }}
    main {{
      width: min(92vw, 420px);
      padding: 32px;
      background: #fffaf3;
      border: 1px solid #ead9c2;
      border-radius: 8px;
      box-shadow: 0 18px 50px rgba(76, 52, 26, 0.12);
    }}
    h1 {{ margin: 0 0 10px; font-size: 24px; }}
    p {{ margin: 0 0 20px; color: #6d5c4b; line-height: 1.7; }}
    label {{ display: block; margin-bottom: 8px; font-size: 14px; color: #4a3828; }}
    input {{
      width: 100%;
      height: 44px;
      border: 1px solid #d8c5ad;
      border-radius: 6px;
      padding: 0 12px;
      font-size: 16px;
      background: white;
    }}
    button {{
      width: 100%;
      height: 44px;
      margin-top: 14px;
      border: 0;
      border-radius: 6px;
      background: #a66f2f;
      color: white;
      font-size: 16px;
      cursor: pointer;
    }}
    button:hover {{ background: #8f5e25; }}
    .error {{
      margin: 0 0 14px;
      padding: 10px 12px;
      border-radius: 6px;
      background: #fff1f0;
      color: #b42318;
      border: 1px solid #ffd5d2;
    }}
  </style>
</head>
<body>
  <main>
    <h1>七猫 IP 平台演示访问</h1>
    <p>这是临时演示入口。请输入访问码后进入系统。</p>
    {error_html}
    <form method="post" action="/demo-access">
      <label for="code">演示访问码</label>
      <input id="code" name="code" type="password" autocomplete="off" autofocus>
      <button type="submit">进入演示</button>
    </form>
  </main>
</body>
</html>"""
        )

    def handle_demo_access(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        data = urllib.parse.parse_qs(body)
        code = (data.get("code") or [""])[0].strip()
        if not demo_access_enabled():
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if not code or not hmac.compare_digest(code, DEMO_ACCESS_CODE):
            self.send_demo_access_page("访问码不正确，请重新输入。")
            return
        cookie = f"{DEMO_COOKIE_NAME}={demo_access_token()}; Path=/; Max-Age={2 * 3600}; SameSite=Lax; HttpOnly"
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def dispatch_api(self, method: str):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            result = self.route(method, path, query)
            if result is None:
                return
            self.send_json(result)
        except ApiError as exc:
            self.send_json({"ok": False, "error": exc.message}, exc.status)
        except Exception as exc:
            print(f"API error: {method} {path}: {exc}")
            self.send_json({"ok": False, "error": "服务器处理失败，请查看终端日志。"}, 500)

    def current_user(self) -> dict | None:
        raw = self.headers.get("Cookie", "")
        jar = cookies.SimpleCookie(raw)
        token = jar.get(COOKIE_NAME).value if COOKIE_NAME in jar else ""
        if not token:
            return None
        with connect_db() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token = ? AND s.expires_at > ? AND u.status = 'active'
                """,
                (token, now_iso()),
            ).fetchone()
            return dict(row) if row else None

    def require_user(self) -> dict:
        user = self.current_user()
        if not user:
            raise ApiError(401, "请先登录。")
        return user

    def require_role(self, *roles: str) -> dict:
        user = self.require_user()
        if user["role"] not in roles:
            raise ApiError(403, "当前账号无权执行该操作。")
        return user

    def is_active_editor(self, user_id: str) -> bool:
        if not user_id:
            return False
        with connect_db() as conn:
            return bool(conn.execute("SELECT id FROM users WHERE id = ? AND role = 'editor' AND status = 'active'", (user_id,)).fetchone())

    def route(self, method: str, path: str, query: dict) -> dict | None:
        if method == "GET" and path == "/api/me":
            return {"ok": True, "user": user_public(self.current_user())}
        if method == "POST" and path == "/api/auth/login":
            return self.handle_login()
        if method == "POST" and path == "/api/auth/logout":
            return self.handle_logout()
        if method == "POST" and path == "/api/auth/register-writer":
            return self.handle_register_writer()
        if method == "GET" and path == "/api/editors":
            return self.handle_list_editors()
        if method == "GET" and path == "/api/ips":
            return self.handle_list_ips(query, "main")
        if method == "GET" and path == "/api/curated-ips":
            return self.handle_list_ips(query, "curated")
        if method == "POST" and path == "/api/import/ips":
            return self.handle_import_ips("main")
        if method == "POST" and path == "/api/import/curated":
            return self.handle_import_ips("curated")
        if method == "POST" and path == "/api/import/link":
            return self.handle_import_link()
        if method == "DELETE" and path == "/api/ips":
            return self.handle_clear_ips()
        if method == "GET" and path == "/api/export/ips":
            return self.handle_export_ips()
        if method == "GET" and path == "/api/submissions":
            return self.handle_list_submissions()
        if method == "POST" and path == "/api/submissions":
            return self.handle_create_submission()
        if method == "GET" and path == "/api/dashboard":
            return self.handle_dashboard()
        if method == "GET" and path == "/api/profile":
            return self.handle_profile(query)
        if method == "POST" and path == "/api/profile":
            return self.handle_update_profile()
        if method == "GET" and path == "/api/users":
            return self.handle_users(query)
        if method == "POST" and path == "/api/admin/users":
            return self.handle_create_user()
        if method == "DELETE" and path.startswith("/api/users/"):
            return self.handle_delete_user(path.rsplit("/", 1)[-1])
        if method == "GET" and path == "/api/messages":
            return self.handle_messages()
        if method == "POST" and path == "/api/messages/read":
            return self.handle_mark_messages_read()
        if method == "POST" and path == "/api/migrate/local-state":
            return self.handle_migrate_local_state()

        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[:2] == ["api", "ips"] and parts[3] == "claim" and method == "POST":
            return self.handle_claim_ip(parts[2])
        if len(parts) == 3 and parts[:2] == ["api", "ips"] and method == "DELETE":
            return self.handle_delete_ip(parts[2])
        if len(parts) == 4 and parts[:2] == ["api", "ips"] and parts[3] == "comments" and method == "GET":
            return self.handle_list_ip_comments(parts[2])
        if len(parts) == 4 and parts[:2] == ["api", "ips"] and parts[3] == "comments" and method == "POST":
            return self.handle_create_ip_comment(parts[2])
        if len(parts) == 4 and parts[:2] == ["api", "submissions"] and parts[3] == "status" and method == "POST":
            return self.handle_update_submission_status(parts[2])
        if len(parts) == 4 and parts[:2] == ["api", "submissions"] and parts[3] == "file" and method == "GET":
            return self.handle_submission_file(parts[2])

        raise ApiError(404, "接口不存在。")

    def handle_login(self) -> dict:
        payload = self.read_json()
        role = (payload.get("role") or "").strip()
        password = payload.get("password") or ""
        username = (payload.get("username") or payload.get("penName") or "").strip()
        if role == "admin":
            username = "admin"
        if role not in {"admin", "editor", "writer"} or not password:
            raise ApiError(400, "请填写完整登录信息。")
        if role != "admin" and not username:
            raise ApiError(400, "请填写用户名。")

        with connect_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE role = ? AND username = ? AND status = 'active'",
                (role, username),
            ).fetchone()
            if not user or not verify_password(password, user["password_hash"]):
                raise ApiError(401, "登录信息不正确。")

            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            conn.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token, user["id"], expires, now_iso()),
            )
            audit(conn, user["id"], "login", "user", user["id"], {"role": role})

        cookie = f"{COOKIE_NAME}={token}; Path=/; Max-Age={SESSION_DAYS * 24 * 3600}; SameSite=Lax; HttpOnly"
        self.send_json({"ok": True, "user": user_public(user)}, extra_headers={"Set-Cookie": cookie})
        return None

    def handle_logout(self) -> dict | None:
        raw = self.headers.get("Cookie", "")
        jar = cookies.SimpleCookie(raw)
        token = jar.get(COOKIE_NAME).value if COOKIE_NAME in jar else ""
        if token:
            with connect_db() as conn:
                conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        self.send_json(
            {"ok": True},
            extra_headers={"Set-Cookie": f"{COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Lax; HttpOnly"},
        )
        return None

    def handle_register_writer(self) -> dict | None:
        payload = self.read_json()
        username = (payload.get("penName") or payload.get("username") or "").strip()
        email = (payload.get("email") or "").strip()
        password = payload.get("password") or ""
        if not username or not email or not password:
            raise ApiError(400, "请填写笔名、邮箱和密码。")
        stamp = now_iso()
        with connect_db() as conn:
            existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            if existing:
                raise ApiError(409, "该笔名已注册。")
            user_id = row_id()
            conn.execute(
                """
                INSERT INTO users (id, role, username, email, password_hash, created_at, updated_at)
                VALUES (?, 'writer', ?, ?, ?, ?, ?)
                """,
                (user_id, username, email, hash_password(password), stamp, stamp),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            conn.execute("INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)", (token, user_id, expires, stamp))
            audit(conn, user_id, "register_writer", "user", user_id)
        cookie = f"{COOKIE_NAME}={token}; Path=/; Max-Age={SESSION_DAYS * 24 * 3600}; SameSite=Lax; HttpOnly"
        self.send_json({"ok": True, "user": user_public(user)}, extra_headers={"Set-Cookie": cookie})
        return None

    def handle_list_editors(self) -> dict:
        with connect_db() as conn:
            rows = conn.execute(
                "SELECT id, role, username, email, notice, status FROM users WHERE role = 'editor' AND status = 'active' ORDER BY username"
            ).fetchall()
        return {"ok": True, "items": [user_public(row) for row in rows]}

    def handle_list_ips(self, query: dict, library_type: str) -> dict:
        page = max(1, int((query.get("page") or ["1"])[0] or 1))
        page_size = min(100, max(1, int((query.get("pageSize") or ["30"])[0] or 30)))
        channel = (query.get("channel") or [""])[0]
        rating = (query.get("rating2026") or [""])[0]
        book = (query.get("bookName") or [""])[0]
        curator_id = (query.get("curatorId") or [""])[0]

        where = ["i.library_type = ?"]
        params: list[str | int] = [library_type]
        if channel:
            where.append("i.channel = ?")
            params.append(channel)
        if rating:
            where.append("i.rating_2026 = ?")
            params.append(rating)
        if book:
            where.append(
                "(i.source_id LIKE ? OR i.book_name LIKE ? OR i.tags LIKE ? OR i.summary LIKE ? OR i.protagonist LIKE ? OR i.full_text_link LIKE ?)"
            )
            like_book = f"%{book}%"
            params.extend([like_book, like_book, like_book, like_book, like_book, like_book])
        if curator_id:
            where.append("i.curator_id = ?")
            params.append(curator_id)
        where_sql = " AND ".join(where)

        with connect_db() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM ips i WHERE {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT i.*, p.assigned_editor_id, p.assigned_writer_id, p.status AS project_status,
                       owner.username AS owner_name, writer.username AS writer_name, curator.username AS curator_name
                FROM ips i
                LEFT JOIN projects p ON p.ip_id = i.id
                LEFT JOIN users owner ON owner.id = p.assigned_editor_id
                LEFT JOIN users writer ON writer.id = p.assigned_writer_id
                LEFT JOIN users curator ON curator.id = i.curator_id
                WHERE {where_sql}
                ORDER BY i.updated_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, (page - 1) * page_size],
            ).fetchall()
            channels = [item[0] for item in conn.execute("SELECT DISTINCT channel FROM ips WHERE library_type = ? AND channel <> '' ORDER BY channel", (library_type,)).fetchall()]
            ratings = [item[0] for item in conn.execute("SELECT DISTINCT rating_2026 FROM ips WHERE library_type = ? AND rating_2026 <> '' ORDER BY rating_2026", (library_type,)).fetchall()]

        return {"ok": True, "items": [ip_to_public(row) for row in rows], "total": total, "page": page, "pageSize": page_size, "channels": channels, "ratings": ratings}

    def handle_import_ips(self, library_type: str) -> dict:
        user = self.require_role("admin", "editor")
        payload = self.read_json()
        rows = payload.get("rows") or []
        source_link = (payload.get("sourceLink") or payload.get("sourceNote") or "").strip()
        if not isinstance(rows, list) or not rows:
            raise ApiError(400, "没有可导入的数据。")
        curator_id = None
        if library_type == "curated":
            curator_id = (payload.get("editorId") or user["id"]).strip()
            if user["role"] == "editor" and curator_id != user["id"]:
                raise ApiError(403, "编辑只能维护自己的严选IP库。")
            if not self.is_active_editor(curator_id):
                raise ApiError(400, "严选 IP 只能归入编辑用户，不能归入管理员。")
        count = 0
        with connect_db() as conn:
            for row in rows:
                if not isinstance(row, dict):
                    continue
                if upsert_ip(conn, row, library_type, user["id"], source_link, curator_id):
                    count += 1
            audit(conn, user["id"], "import_ips", "ip", "", {"libraryType": library_type, "count": count})
        return {"ok": True, "count": count}

    def handle_import_link(self) -> dict:
        user = self.require_role("admin", "editor")
        payload = self.read_json()
        link = (payload.get("link") or "").strip()
        library_type = (payload.get("libraryType") or "main").strip()
        editor_id = (payload.get("editorId") or "").strip() or None
        if not link:
            raise ApiError(400, "请先填写链接。")
        if library_type not in {"main", "curated"}:
            raise ApiError(400, "未知导入类型。")
        if library_type == "curated" and user["role"] == "editor" and editor_id and editor_id != user["id"]:
            raise ApiError(403, "编辑只能维护自己的严选IP库。")
        if library_type == "curated":
            curator_check = editor_id or user["id"]
            if not self.is_active_editor(curator_check):
                raise ApiError(400, "严选 IP 只能归入编辑用户，不能归入管理员。")

        try:
            with urllib.request.urlopen(link, timeout=20) as resp:
                content_type = resp.headers.get_content_type()
                text = resp.read().decode(resp.headers.get_content_charset() or "utf-8", errors="replace")
        except Exception as exc:
            raise ApiError(400, f"无法读取链接内容：{exc}")

        if "xlsx" in link.lower() or content_type in {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}:
            raise ApiError(400, "当前链接导入仅支持 CSV/TSV/TXT 文本链接，不支持直接解析 XLSX。请先下载为 CSV 再导入。")

        delimiter = "\t" if "\t" in text and text.count("\t") >= text.count(",") else ","
        if "csv" not in content_type and "text" not in content_type and "\n" not in text:
            raise ApiError(400, "链接内容不像可解析表格文本，请确认它是公开可访问的 CSV/TSV/TXT。")

        rows = [part.strip() for part in text.splitlines() if part.strip()]
        if len(rows) < 2:
            raise ApiError(400, "链接内容行数不足，至少需要表头和一行数据。")
        parsed = [split_table_line(row, delimiter) for row in rows] if False else parse_link_rows(text, delimiter)

        count = 0
        with connect_db() as conn:
            if library_type == "curated":
                curator_id = editor_id or user["id"]
                if user["role"] == "editor" and curator_id != user["id"]:
                    raise ApiError(403, "编辑只能维护自己的严选IP库。")
            else:
                curator_id = None
            for row in parsed:
                if upsert_ip(conn, row, library_type, user["id"], link, curator_id):
                    count += 1
            audit(conn, user["id"], "import_link", "ip", "", {"libraryType": library_type, "count": count, "link": link})
        return {"ok": True, "count": count}

    def handle_claim_ip(self, ip_id: str) -> dict:
        user = self.require_role("admin", "editor")
        with connect_db() as conn:
            ip = conn.execute("SELECT * FROM ips WHERE id = ? AND library_type = 'main'", (ip_id,)).fetchone()
            if not ip:
                raise ApiError(404, "IP 不存在。")
            project = ensure_project(conn, ip_id)
            if project["assigned_editor_id"] and project["assigned_editor_id"] != user["id"] and user["role"] != "admin":
                raise ApiError(403, "该 IP 已被其他编辑认领。")
            conn.execute(
                "UPDATE projects SET assigned_editor_id = ?, status = ?, updated_at = ? WHERE ip_id = ?",
                (user["id"], "已分配编辑", now_iso(), ip_id),
            )
            conn.execute(
                "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'project', ?, ?, ?, ?, ?)",
                (row_id(), project["id"], "已分配编辑", f"IP 已由 {user['username']} 认领", user["id"], now_iso()),
            )
            audit(conn, user["id"], "claim_ip", "ip", ip_id)
        return {"ok": True}

    def handle_delete_ip(self, ip_id: str) -> dict:
        user = self.require_role("admin", "editor")
        with connect_db() as conn:
            ip = conn.execute(
                """
                SELECT i.*, p.assigned_editor_id FROM ips i
                LEFT JOIN projects p ON p.ip_id = i.id
                WHERE i.id = ?
                """,
                (ip_id,),
            ).fetchone()
            if not ip:
                raise ApiError(404, "IP 不存在。")
            if user["role"] != "admin" and ip["assigned_editor_id"] != user["id"]:
                raise ApiError(403, "只能删除自己认领的 IP。")
            conn.execute("DELETE FROM ips WHERE id = ?", (ip_id,))
            audit(conn, user["id"], "delete_ip", "ip", ip_id)
        return {"ok": True}

    def require_ip_collaboration_access(self, conn: sqlite3.Connection, ip_id: str, user: dict) -> sqlite3.Row:
        ip = conn.execute("SELECT * FROM ips WHERE id = ? AND library_type = 'main'", (ip_id,)).fetchone()
        if not ip:
            raise ApiError(404, "IP 不存在。")
        if user["role"] in {"admin", "editor"}:
            return ip
        submitted = conn.execute(
            "SELECT id FROM submissions WHERE ip_id = ? AND writer_id = ? LIMIT 1",
            (ip_id, user["id"]),
        ).fetchone()
        if not submitted:
            raise ApiError(403, "编剧需要先上传该 IP 的稿件，才能参与协作留言。")
        return ip

    def handle_list_ip_comments(self, ip_id: str) -> dict:
        user = self.require_user()
        with connect_db() as conn:
            ip = self.require_ip_collaboration_access(conn, ip_id, user)
            rows = conn.execute(
                """
                SELECT c.*, u.username AS author_name, u.role AS author_role
                FROM comments c
                LEFT JOIN users u ON u.id = c.author_user_id
                WHERE c.ip_id = ?
                ORDER BY c.created_at ASC
                """,
                (ip_id,),
            ).fetchall()
        return {"ok": True, "ip": {"id": ip["id"], "title": ip["book_name"] or ip["source_id"]}, "items": [comment_public(row) for row in rows]}

    def handle_create_ip_comment(self, ip_id: str) -> dict:
        user = self.require_user()
        payload = self.read_json()
        body = (payload.get("body") or "").strip()
        if not body:
            raise ApiError(400, "请输入协作留言内容。")
        if len(body) > 1000:
            raise ApiError(400, "协作留言最多 1000 字。")
        stamp = now_iso()
        with connect_db() as conn:
            ip = self.require_ip_collaboration_access(conn, ip_id, user)
            comment_id = row_id()
            conn.execute(
                """
                INSERT INTO comments (id, ip_id, author_user_id, body, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (comment_id, ip_id, user["id"], body, stamp),
            )
            project = ensure_project(conn, ip_id)
            conn.execute(
                "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'project', ?, '协作留言', ?, ?, ?)",
                (row_id(), project["id"], "新增协作留言", user["id"], stamp),
            )
            recipients = set()
            project_row = conn.execute("SELECT assigned_editor_id, assigned_writer_id FROM projects WHERE ip_id = ?", (ip_id,)).fetchone()
            if project_row:
                recipients.update([project_row["assigned_editor_id"], project_row["assigned_writer_id"]])
            submission_rows = conn.execute("SELECT writer_id, receiver_id FROM submissions WHERE ip_id = ?", (ip_id,)).fetchall()
            for row in submission_rows:
                recipients.update([row["writer_id"], row["receiver_id"]])
            recipients.discard(None)
            recipients.discard(user["id"])
            title = ip["book_name"] or ip["source_id"]
            for recipient_id in recipients:
                create_message(conn, recipient_id, "新的协作留言", f"《{title}》有新的协作留言，请前往 IP 库查看。")
            audit(conn, user["id"], "create_comment", "ip", ip_id, {"commentId": comment_id})
        return {"ok": True, "id": comment_id}

    def handle_clear_ips(self) -> dict:
        user = self.require_role("admin")
        with connect_db() as conn:
            conn.execute("DELETE FROM ips WHERE library_type = 'main'")
            audit(conn, user["id"], "clear_ips", "ip", "")
        return {"ok": True}

    def handle_export_ips(self) -> dict | None:
        self.require_role("admin", "editor")
        with connect_db() as conn:
            rows = conn.execute(
                """
                SELECT source_id, book_name, length_type, word_count, channel, tags, summary,
                       protagonist, rating_2026, gender_version, full_text_link
                FROM ips WHERE library_type = 'main'
                ORDER BY updated_at DESC
                """
            ).fetchall()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([item[1] for item in IP_COLUMNS])
        for row in rows:
            writer.writerow([row["source_id"], row["book_name"], row["length_type"], row["word_count"], row["channel"], row["tags"], row["summary"], row["protagonist"], row["rating_2026"], row["gender_version"], row["full_text_link"]])
        self.send_csv("qimao-ip-export.csv", output.getvalue())
        return None

    def handle_list_submissions(self) -> dict:
        user = self.require_user()
        where = []
        params = []
        if user["role"] == "writer":
            where.append("s.writer_id = ?")
            params.append(user["id"])
        elif user["role"] == "editor":
            where.append("s.receiver_id = ?")
            params.append(user["id"])
        where_sql = "WHERE " + " AND ".join(where) if where else ""
        with connect_db() as conn:
            rows = conn.execute(
                f"""
                SELECT s.*, i.source_id, i.book_name, w.username AS writer_name, w.email AS writer_email, r.username AS receiver_name
                FROM submissions s
                JOIN ips i ON i.id = s.ip_id
                JOIN users w ON w.id = s.writer_id
                LEFT JOIN users r ON r.id = s.receiver_id
                {where_sql}
                ORDER BY s.created_at DESC
                """,
                params,
            ).fetchall()
        return {"ok": True, "items": [submission_public(row) for row in rows]}

    def handle_submission_file(self, submission_id: str) -> None:
        user = self.require_user()
        with connect_db() as conn:
            row = conn.execute(
                """
                SELECT s.*, i.book_name, i.source_id
                FROM submissions s
                JOIN ips i ON i.id = s.ip_id
                WHERE s.id = ?
                """,
                (submission_id,),
            ).fetchone()
        if not row:
            raise ApiError(404, "稿件不存在。")
        allowed = (
            user["role"] == "admin"
            or row["writer_id"] == user["id"]
            or row["receiver_id"] == user["id"]
        )
        if not allowed:
            raise ApiError(403, "无权打开该稿件。")
        if not row["file_path"]:
            raise ApiError(404, "该稿件没有可打开的文件。")
        file_path = (ROOT / row["file_path"]).resolve()
        try:
            file_path.relative_to(ROOT)
        except ValueError:
            raise ApiError(403, "文件路径无效。")
        if not file_path.exists() or not file_path.is_file():
            raise ApiError(404, "稿件文件不存在。")
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(file_path.stat().st_size))
        self.send_header("Content-Disposition", f"inline; filename*=UTF-8''{urllib.parse.quote(row['file_name'])}")
        self.end_headers()
        with file_path.open("rb") as file:
            shutil.copyfileobj(file, self.wfile)
        return None

    def choose_receiver(self, conn: sqlite3.Connection, ip_id: str) -> tuple[str | None, bool]:
        project = ensure_project(conn, ip_id)
        if project["assigned_editor_id"]:
            return project["assigned_editor_id"], False
        rows = conn.execute("SELECT id FROM users WHERE role = 'editor' AND status = 'active' ORDER BY username").fetchall()
        if not rows:
            rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'active' ORDER BY username").fetchall()
        if not rows:
            return None, True
        choice = random.choice(rows)["id"]
        conn.execute("UPDATE projects SET assigned_editor_id = ?, status = ?, updated_at = ? WHERE ip_id = ?", (choice, "已分配编辑", now_iso(), ip_id))
        return choice, True

    def handle_create_submission(self) -> dict:
        user = self.require_role("writer")
        content_type = self.headers.get("Content-Type", "")
        payload = self.read_multipart_form() if content_type.startswith("multipart/form-data") else self.read_json()
        ip_id = (payload.get("ipId") or "").strip()
        note = (payload.get("note") or "").strip()
        uploaded_file = payload.get("file")
        if isinstance(uploaded_file, dict):
            file_name = safe_filename(str(uploaded_file.get("filename") or ""))
            file_bytes = uploaded_file.get("content") or b""
            file_size = len(file_bytes)
        else:
            file_name = safe_filename((payload.get("fileName") or "").strip())
            file_bytes = b""
            file_size = int(payload.get("fileSize") or 0)
        if not ip_id or not file_name or (isinstance(uploaded_file, dict) and not file_bytes):
            raise ApiError(400, "请选择 IP 和需要上传的文档。")
        stamp = now_iso()
        with connect_db() as conn:
            ip = conn.execute("SELECT * FROM ips WHERE id = ? AND library_type = 'main'", (ip_id,)).fetchone()
            if not ip:
                raise ApiError(404, "IP 不存在。")
            receiver_id, self_submission = self.choose_receiver(conn, ip_id)
            existing = conn.execute(
                """
                SELECT id FROM submissions
                WHERE ip_id = ? AND writer_id = ?
                ORDER BY updated_at DESC, created_at DESC
                LIMIT 1
                """,
                (ip_id, user["id"]),
            ).fetchone()
            target_sub_id = existing["id"] if existing else row_id()
            stored_path = ""
            if file_bytes:
                upload_folder = UPLOAD_DIR / user["id"] / ip_id
                upload_folder.mkdir(parents=True, exist_ok=True)
                stored_filename = f"{target_sub_id}-{int(time.time())}-{file_name}"
                target_path = upload_folder / stored_filename
                target_path.write_bytes(file_bytes)
                stored_path = str(target_path.relative_to(ROOT))
            if existing:
                sub_id = target_sub_id
                conn.execute(
                    """
                    UPDATE submissions
                    SET receiver_id = ?, file_name = ?, file_size = ?, file_path = ?, note = ?, status = 'pending',
                        self_submission = ?, review_note = '', updated_at = ?
                    WHERE id = ?
                    """,
                    (receiver_id, file_name, file_size, stored_path, note, 1 if self_submission else 0, stamp, sub_id),
                )
                history_text = f"稿件已替换：{file_name}"
            else:
                sub_id = target_sub_id
                conn.execute(
                    """
                    INSERT INTO submissions (id, ip_id, writer_id, receiver_id, file_name, file_size, file_path, note, status, self_submission, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                    """,
                    (sub_id, ip_id, user["id"], receiver_id, file_name, file_size, stored_path, note, 1 if self_submission else 0, stamp, stamp),
                )
                history_text = f"稿件已提交：{file_name}"
            project = ensure_project(conn, ip_id)
            conn.execute("UPDATE projects SET assigned_writer_id = ?, status = ?, updated_at = ? WHERE ip_id = ?", (user["id"], "已提交", stamp, ip_id))
            conn.execute(
                "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'submission', ?, 'pending', ?, ?, ?)",
                (row_id(), sub_id, history_text, user["id"], stamp),
            )
            conn.execute(
                "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'project', ?, '已提交', ?, ?, ?)",
                (row_id(), project["id"], f"{user['username']} 提交了稿件", user["id"], stamp),
            )
            if receiver_id:
                create_message(conn, receiver_id, "收到新稿件", f"{user['username']} 已提交《{ip['book_name'] or ip['source_id']}》稿件：{file_name}")
            audit(conn, user["id"], "create_submission", "submission", sub_id, {"ipId": ip_id, "fileName": file_name})
        return {"ok": True, "id": sub_id}

    def handle_update_submission_status(self, submission_id: str) -> dict:
        user = self.require_role("admin", "editor")
        payload = self.read_json()
        action = (payload.get("action") or "").strip()
        reason = (payload.get("reason") or "").strip()
        status_map = {
            "reject": ("returned", "驳回"),
            "review": ("initial_passed", "初审通过"),
            "initialPass": ("initial_passed", "初审通过"),
            "reviewReject": ("review_rejected", "复审驳回"),
            "signed": ("signable", "可签约"),
            "signable": ("signable", "可签约"),
        }
        if action not in status_map:
            raise ApiError(400, "未知审核动作。")
        if action in {"reject", "reviewReject"} and not reason:
            raise ApiError(400, "请填写原因或修改建议。")
        status, project_status = status_map[action]
        stamp = now_iso()
        with connect_db() as conn:
            sub = conn.execute(
                """
                SELECT s.*, i.book_name, i.source_id, p.id AS project_id
                FROM submissions s
                JOIN ips i ON i.id = s.ip_id
                LEFT JOIN projects p ON p.ip_id = s.ip_id
                WHERE s.id = ?
                """,
                (submission_id,),
            ).fetchone()
            if not sub:
                raise ApiError(404, "稿件不存在。")
            if user["role"] != "admin" and sub["receiver_id"] != user["id"]:
                raise ApiError(403, "只能处理分配给自己的稿件。")
            conn.execute(
                "UPDATE submissions SET status = ?, review_note = ?, updated_at = ? WHERE id = ?",
                (status, reason, stamp, submission_id),
            )
            conn.execute("UPDATE projects SET status = ?, updated_at = ? WHERE ip_id = ?", (project_status, stamp, sub["ip_id"]))
            conn.execute(
                "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'submission', ?, ?, ?, ?, ?)",
                (row_id(), submission_id, status, reason or project_status, user["id"], stamp),
            )
            if sub["project_id"]:
                conn.execute(
                    "INSERT INTO status_history (id, entity_type, entity_id, status, note, actor_user_id, created_at) VALUES (?, 'project', ?, ?, ?, ?, ?)",
                    (row_id(), sub["project_id"], project_status, reason or project_status, user["id"], stamp),
                )
            title = sub["book_name"] or sub["source_id"]
            create_message(conn, sub["writer_id"], "稿件审核通知", f"《{title}》状态更新为：{project_status}。{reason}")
            audit(conn, user["id"], "update_submission_status", "submission", submission_id, {"status": status})
        return {"ok": True}

    def handle_dashboard(self) -> dict:
        user = self.require_user()
        with connect_db() as conn:
            if user["role"] == "writer":
                owned_ip_count = 0
                received_count = conn.execute("SELECT COUNT(*) FROM submissions WHERE writer_id = ?", (user["id"],)).fetchone()[0]
                self_count = conn.execute("SELECT COUNT(*) FROM submissions WHERE writer_id = ? AND self_submission = 1", (user["id"],)).fetchone()[0]
                project_rows = []
                submission_rows = conn.execute(
                    """
                    SELECT s.*, i.source_id, i.book_name, w.username AS writer_name, w.email AS writer_email, r.username AS receiver_name
                    FROM submissions s
                    JOIN ips i ON i.id = s.ip_id
                    JOIN users w ON w.id = s.writer_id
                    LEFT JOIN users r ON r.id = s.receiver_id
                    WHERE s.writer_id = ?
                    ORDER BY s.updated_at DESC LIMIT 8
                    """,
                    (user["id"],),
                ).fetchall()
            else:
                if user["role"] == "admin":
                    project_filter = ""
                    submission_filter = ""
                    params = []
                else:
                    project_filter = "WHERE p.assigned_editor_id = ?"
                    submission_filter = "WHERE s.receiver_id = ?"
                    params = [user["id"]]
                owned_ip_count = conn.execute(f"SELECT COUNT(*) FROM projects p {project_filter}", params).fetchone()[0]
                received_count = conn.execute(f"SELECT COUNT(*) FROM submissions s {submission_filter}", params).fetchone()[0]
                self_count = conn.execute(f"SELECT COUNT(*) FROM submissions s {submission_filter + (' AND' if submission_filter else 'WHERE')} s.self_submission = 1", params).fetchone()[0]
                project_rows = conn.execute(
                    f"""
                    SELECT i.*, p.assigned_editor_id, p.assigned_writer_id, p.status AS project_status,
                           owner.username AS owner_name, writer.username AS writer_name, curator.username AS curator_name
                    FROM projects p
                    JOIN ips i ON i.id = p.ip_id
                    LEFT JOIN users owner ON owner.id = p.assigned_editor_id
                    LEFT JOIN users writer ON writer.id = p.assigned_writer_id
                    LEFT JOIN users curator ON curator.id = i.curator_id
                    {project_filter}
                    ORDER BY p.updated_at DESC LIMIT 8
                    """,
                    params,
                ).fetchall()
                submission_rows = conn.execute(
                    f"""
                    SELECT s.*, i.source_id, i.book_name, w.username AS writer_name, w.email AS writer_email, r.username AS receiver_name
                    FROM submissions s
                    JOIN ips i ON i.id = s.ip_id
                    JOIN users w ON w.id = s.writer_id
                    LEFT JOIN users r ON r.id = s.receiver_id
                    {submission_filter}
                    ORDER BY s.updated_at DESC LIMIT 8
                    """,
                    params,
                ).fetchall()
        return {
            "ok": True,
            "metrics": {
                "ownedIpCount": owned_ip_count,
                "receivedSubmissionCount": received_count,
                "selfSubmissionCount": self_count,
            },
            "projects": [ip_to_public(row) for row in project_rows],
            "submissions": [submission_public(row) for row in submission_rows],
        }

    def handle_profile(self, query: dict) -> dict:
        user = self.require_user()
        target_id = (query.get("id") or [user["id"]])[0]
        with connect_db() as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
            if not target:
                raise ApiError(404, "用户不存在。")
            if target["role"] == "writer" and user["role"] == "writer" and target["id"] != user["id"]:
                raise ApiError(403, "无法查看其他编剧主页。")
            if target["role"] == "writer":
                submissions = conn.execute(
                    """
                    SELECT s.*, i.source_id, i.book_name, w.username AS writer_name, w.email AS writer_email, r.username AS receiver_name
                    FROM submissions s
                    JOIN ips i ON i.id = s.ip_id
                    JOIN users w ON w.id = s.writer_id
                    LEFT JOIN users r ON r.id = s.receiver_id
                    WHERE s.writer_id = ?
                    ORDER BY s.created_at DESC
                    """,
                    (target_id,),
                ).fetchall()
                signed = sum(1 for item in submissions if item["status"] in {"signed", "signable"})
                return {"ok": True, "user": user_public(target), "submissions": [submission_public(row) for row in submissions], "metrics": {"submissionCount": len(submissions), "signedCount": signed}}
            submissions = conn.execute(
                """
                SELECT s.*, i.source_id, i.book_name, w.username AS writer_name, w.email AS writer_email, r.username AS receiver_name
                FROM submissions s
                JOIN ips i ON i.id = s.ip_id
                JOIN users w ON w.id = s.writer_id
                LEFT JOIN users r ON r.id = s.receiver_id
                WHERE (? = 'admin' OR s.receiver_id = ?)
                ORDER BY s.created_at DESC
                """,
                (target["role"], target_id),
            ).fetchall()
            return {"ok": True, "user": user_public(target), "submissions": [submission_public(row) for row in submissions], "metrics": {"receivedCount": len(submissions), "signedCount": sum(1 for item in submissions if item["status"] in {"signed", "signable"})}}

    def handle_update_profile(self) -> dict:
        user = self.require_user()
        payload = self.read_json()
        email = (payload.get("email") or "").strip()
        notice = (payload.get("notice") or "").strip()
        with connect_db() as conn:
            conn.execute("UPDATE users SET email = ?, notice = ?, updated_at = ? WHERE id = ?", (email, notice, now_iso(), user["id"]))
            audit(conn, user["id"], "update_profile", "user", user["id"])
        return {"ok": True}

    def handle_users(self, query: dict) -> dict:
        self.require_role("admin")
        role = (query.get("role") or [""])[0]
        params = []
        where = ""
        if role:
            where = "WHERE role = ?"
            params.append(role)
        with connect_db() as conn:
            rows = conn.execute(f"SELECT * FROM users {where} ORDER BY role, created_at DESC", params).fetchall()
        return {"ok": True, "items": [user_public(row) for row in rows]}

    def handle_create_user(self) -> dict:
        admin = self.require_role("admin")
        payload = self.read_json()
        role = (payload.get("role") or "editor").strip()
        username = (payload.get("username") or "").strip()
        email = (payload.get("email") or "").strip()
        password = payload.get("password") or ""
        if role not in {"editor", "admin"}:
            raise ApiError(400, "管理员只能创建编辑或管理员账号。")
        if not username or not password:
            raise ApiError(400, "请填写用户名和密码。")
        stamp = now_iso()
        with connect_db() as conn:
            if conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                raise ApiError(409, "该用户名已存在。")
            user_id = row_id()
            conn.execute(
                "INSERT INTO users (id, role, username, email, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, role, username, email, hash_password(password), stamp, stamp),
            )
            audit(conn, admin["id"], "create_user", "user", user_id, {"role": role, "username": username})
        return {"ok": True, "id": user_id}

    def handle_delete_user(self, user_id: str) -> dict:
        admin = self.require_role("admin")
        with connect_db() as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not target:
                raise ApiError(404, "用户不存在。")
            if target["role"] == "admin":
                raise ApiError(403, "不能删除管理员账号。")
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            audit(conn, admin["id"], "delete_user", "user", user_id, {"role": target["role"], "username": target["username"]})
        return {"ok": True}

    def handle_messages(self) -> dict:
        user = self.require_user()
        with connect_db() as conn:
            rows = conn.execute("SELECT * FROM messages WHERE user_id = ? ORDER BY created_at DESC LIMIT 50", (user["id"],)).fetchall()
        return {"ok": True, "items": [dict(row) for row in rows]}

    def handle_mark_messages_read(self) -> dict:
        user = self.require_user()
        with connect_db() as conn:
            conn.execute("UPDATE messages SET is_read = 1 WHERE user_id = ?", (user["id"],))
        return {"ok": True}

    def handle_migrate_local_state(self) -> dict:
        admin = self.require_role("admin")
        payload = self.read_json()
        imported = {"writers": 0, "editors": 0, "ips": 0, "curatedIps": 0, "submissions": 0, "messages": 0}
        stamp = now_iso()
        with connect_db() as conn:
            for writer in payload.get("writers") or []:
                username = (writer.get("penName") or writer.get("username") or "").strip()
                if not username:
                    continue
                if conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                    continue
                conn.execute(
                    "INSERT INTO users (id, role, username, email, password_hash, created_at, updated_at) VALUES (?, 'writer', ?, ?, ?, ?, ?)",
                    (writer.get("id") or row_id(), username, writer.get("email") or "", hash_password(writer.get("password") or "writer12345"), stamp, stamp),
                )
                imported["writers"] += 1
            for editor in payload.get("editors") or []:
                role = "admin" if editor.get("role") == "admin" else "editor"
                if role == "admin":
                    continue
                username = (editor.get("username") or editor.get("name") or "").strip()
                if not username:
                    continue
                if conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                    continue
                conn.execute(
                    "INSERT INTO users (id, role, username, email, password_hash, notice, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (editor.get("id") or row_id(), role, username, editor.get("email") or "", hash_password(editor.get("password") or "editor12345"), editor.get("notice") or "", stamp, stamp),
                )
                imported["editors"] += 1
            for item in payload.get("ips") or []:
                if upsert_ip(conn, item, "main", admin["id"], item.get("sourceLink") or ""):
                    if item.get("ownerId"):
                        owner = conn.execute("SELECT id FROM users WHERE id = ?", (item["ownerId"],)).fetchone()
                        if owner:
                            ensure_project(conn, item.get("id"))
                            conn.execute("UPDATE projects SET assigned_editor_id = ?, status = ?, updated_at = ? WHERE ip_id = ?", (item["ownerId"], "已分配编辑", stamp, item.get("id")))
                    imported["ips"] += 1
            for item in payload.get("curatedIps") or []:
                if upsert_ip(conn, item, "curated", admin["id"], item.get("sourceLink") or "", item.get("curatorId")):
                    imported["curatedIps"] += 1
            for item in payload.get("submissions") or []:
                if not item.get("ipId") or not item.get("writerId") or not item.get("fileName"):
                    continue
                if conn.execute("SELECT id FROM submissions WHERE id = ?", (item.get("id"),)).fetchone():
                    continue
                if not conn.execute("SELECT id FROM ips WHERE id = ?", (item["ipId"],)).fetchone():
                    continue
                if not conn.execute("SELECT id FROM users WHERE id = ?", (item["writerId"],)).fetchone():
                    continue
                receiver_id = item.get("receiverId") if item.get("receiverId") and conn.execute("SELECT id FROM users WHERE id = ?", (item.get("receiverId"),)).fetchone() else None
                conn.execute(
                    """
                    INSERT INTO submissions (id, ip_id, writer_id, receiver_id, file_name, file_size, note, status, self_submission, review_note, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?)
                    """,
                    (item.get("id") or row_id(), item["ipId"], item["writerId"], receiver_id, item.get("fileName"), item.get("note") or "", item.get("status") or "pending", 1 if item.get("selfSubmission") else 0, item.get("reviewNote") or "", stamp, stamp),
                )
                imported["submissions"] += 1
            for item in payload.get("messages") or []:
                if not item.get("userId"):
                    continue
                conn.execute(
                    "INSERT OR IGNORE INTO messages (id, user_id, title, body, is_read, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (item.get("id") or row_id(), item.get("userId"), item.get("title") or "消息", item.get("body") or "", 1 if item.get("read") or item.get("is_read") else 0, item.get("createdAt") or stamp),
                )
                imported["messages"] += 1
            audit(conn, admin["id"], "migrate_local_state", "migration", "", imported)
        return {"ok": True, "imported": imported}


if __name__ == "__main__":
    init_db()
    local_ip = get_local_ip()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), QimaoHandler)
    print("七猫IP改编一体化平台已启动")
    print(f"本机打开：http://127.0.0.1:{PORT}")
    print(f"同一网络其他电脑打开：http://{local_ip}:{PORT}")
    print("管理员入口：右上角“管理员入口”，默认密钥来自 QIMAO_ADMIN_PASSWORD，未设置时沿用旧密钥。")
    if demo_access_enabled():
        print("临时演示访问码保护：已开启。外部访问需先输入 QIMAO_DEMO_ACCESS_CODE。")
    print("保持这个窗口不要关闭；关闭后网站会停止访问。")
    server.serve_forever()
