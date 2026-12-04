"""Autenticação: usuários do painel (sessão por cookie) e chaves de API da extensão."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from . import config, db

SESSION_DAYS = 14


def hash_password(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return f"pbkdf2${salt}${h}"


def check_password(pw, stored):
    try:
        _, salt, h = stored.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(pw, salt), stored)


def _h(token):
    return hashlib.sha256((config.SECRET_KEY + token).encode()).hexdigest()


def needs_setup():
    return not db.one("SELECT id FROM users LIMIT 1")


def ensure_admin():
    if needs_setup() and config.ADMIN_PASSWORD:
        db.insert("users", {"username": config.ADMIN_USER, "role": "admin", "active": 1,
                            "password_hash": hash_password(config.ADMIN_PASSWORD),
                            "created_at": db.now_iso()})


def login(username, password):
    u = db.one("SELECT * FROM users WHERE username=? AND active=1", (username,))
    if not u or not check_password(password, u["password_hash"]):
        return None
    token = secrets.token_urlsafe(32)
    exp = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
    db.insert("sessions", {"token_hash": _h(token), "user_id": u["id"],
                           "created_at": db.now_iso(), "expires_at": exp})
    db.update("users", u["id"], {"last_login": db.now_iso()})
    db.log("info", "auth", f"Login de {username}")
    return token


def logout(token):
    db.execute("DELETE FROM sessions WHERE token_hash=?", (_h(token),))


def user_from_session(token):
    if not token:
        return None
    s = db.one("SELECT * FROM sessions WHERE token_hash=?", (_h(token),))
    if not s or s["expires_at"] < datetime.now(timezone.utc).isoformat():
        return None
    u = db.one("SELECT id, username, role FROM users WHERE id=? AND active=1", (s["user_id"],))
    return u


def create_api_key(name):
    key = "sv_" + secrets.token_urlsafe(32)
    kid = db.insert("api_keys", {"name": name, "key_hash": _h(key), "prefix": key[:10],
                                 "active": 1, "created_at": db.now_iso()})
    db.log("info", "auth", f"Chave de API criada: {name}")
    return kid, key


def check_api_key(key, info=None):
    if not key:
        return None
    k = db.one("SELECT * FROM api_keys WHERE key_hash=? AND active=1", (_h(key),))
    if k:
        db.update("api_keys", k["id"], {"last_used_at": db.now_iso(), "last_info": info or ""})
    return k
