import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

APP_DB = "data/app.db"
COOKIE = "session"
SESSION_DAYS = 14
USERNAME_RE = re.compile(r"[A-Za-z0-9_]{3,30}")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

router = APIRouter()


@contextmanager
def db():
    con = sqlite3.connect(APP_DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    os.makedirs("data", exist_ok=True)
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            book_id INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, book_id)
        );
        """)
        # migrare: adaugă coloana email dacă tabelul a fost creat fără ea
        cols = [r["name"] for r in con.execute("PRAGMA table_info(users)")]
        if "email" not in cols:
            con.execute("ALTER TABLE users ADD COLUMN email TEXT")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email COLLATE NOCASE)")
        con.execute("DELETE FROM sessions WHERE expires_at < ?", (int(time.time()),))


# ---------- parole ----------
def hash_password(password):
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + "$" + h.hex()


def check_password(password, stored):
    salt_hex, h_hex = stored.split("$")
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
    return hmac.compare_digest(h.hex(), h_hex)


# ---------- sesiuni ----------
def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(con, user_id, response):
    token = secrets.token_urlsafe(32)
    expires = int(time.time()) + SESSION_DAYS * 86400
    con.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (_token_hash(token), user_id, expires))
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400,
                        httponly=True, samesite="lax")


def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with db() as con:
        row = con.execute(
            """SELECT u.id, u.username FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash = ? AND s.expires_at > ?""",
            (_token_hash(token), int(time.time()))).fetchone()
    return dict(row) if row else None


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(401, "Autentificare necesară")
    return user


# ---------- endpoint-uri ----------
class RegisterData(BaseModel):
    username: str
    email: str
    password: str


class LoginData(BaseModel):
    username: str        # numele de utilizator sau emailul
    password: str


@router.post("/api/register")
def register(c: RegisterData, response: Response):
    username = c.username.strip()
    email = c.email.strip().lower()
    if not USERNAME_RE.fullmatch(username):
        raise HTTPException(400, "Numele de utilizator: 3–30 caractere, doar litere, cifre și _")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise HTTPException(400, "Adresa de email nu este validă (de exemplu nume@exemplu.ro)")
    if not (8 <= len(c.password) <= 128):
        raise HTTPException(400, "Parola trebuie să aibă cel puțin 8 caractere")
    with db() as con:
        if con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise HTTPException(409, "Numele de utilizator este deja folosit")
        if con.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
            raise HTTPException(409, "Există deja un cont cu acest email")
        try:
            cur = con.execute("INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                              (username, email, hash_password(c.password)))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Contul există deja")
        create_session(con, cur.lastrowid, response)
        user_id = cur.lastrowid
    return {"user": {"id": user_id, "username": username}}


@router.post("/api/login")
def login(c: LoginData, response: Response):
    ident = c.username.strip()
    with db() as con:
        row = con.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ? OR lower(email) = lower(?)",
            (ident, ident)).fetchone()
        if not row or not check_password(c.password, row["password_hash"]):
            raise HTTPException(401, "Date de autentificare greșite")
        create_session(con, row["id"], response)
    return {"user": {"id": row["id"], "username": row["username"]}}


@router.post("/api/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with db() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/api/me")
def me(request: Request):
    return {"user": current_user(request)}