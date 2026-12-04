"""Camada de banco de dados. Funciona com SQLite (desenvolvimento) e PostgreSQL (produção).
SQL escrito com placeholders '?' — convertidos para '%s' no PostgreSQL."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import config

_lock = threading.RLock()
IS_PG = config.DATABASE_URL.startswith(("postgres://", "postgresql://"))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sqlite_path():
    p = config.DATABASE_URL.replace("sqlite:///", "", 1)
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def connect():
    if IS_PG:
        import psycopg2
        import psycopg2.extras
        con = psycopg2.connect(config.DATABASE_URL)
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
    else:
        with _lock:
            con = sqlite3.connect(_sqlite_path(), timeout=30)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            try:
                yield con
                con.commit()
            except Exception:
                con.rollback()
                raise
            finally:
                con.close()


def _sql(q):
    return q.replace("?", "%s") if IS_PG else q


def _cursor(con):
    if IS_PG:
        import psycopg2.extras
        return con.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    return con.cursor()


def query(q, params=()):
    with connect() as con:
        cur = _cursor(con)
        cur.execute(_sql(q), params)
        return [dict(r) for r in cur.fetchall()]


def one(q, params=()):
    r = query(q, params)
    return r[0] if r else None


def scalar(q, params=()):
    r = one(q, params)
    return next(iter(r.values())) if r else None


def execute(q, params=()):
    with connect() as con:
        cur = _cursor(con)
        cur.execute(_sql(q), params)
        return cur.rowcount


def insert(table, data):
    cols = list(data.keys())
    vals = [_enc(data[c]) for c in cols]
    q = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) RETURNING id"
    with connect() as con:
        cur = _cursor(con)
        cur.execute(_sql(q), vals)
        row = cur.fetchone()
        return row["id"] if IS_PG else row[0]


def update(table, id_, data):
    if not data:
        return 0
    cols = list(data.keys())
    q = f"UPDATE {table} SET {','.join(c + '=?' for c in cols)} WHERE id=?"
    return execute(q, [_enc(data[c]) for c in cols] + [id_])


def delete(table, id_):
    return execute(f"DELETE FROM {table} WHERE id=?", (id_,))


def _enc(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, bool):
        return int(v)
    return v


def jload(v, default=None):
    if v is None or v == "":
        return default
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v)
    except Exception:
        return default


# ------------------------------------------------------------------ esquema
PK = "BIGSERIAL PRIMARY KEY" if IS_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
  id {PK}, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT DEFAULT 'admin', active INTEGER DEFAULT 1, created_at TEXT, last_login TEXT);
CREATE TABLE IF NOT EXISTS sessions (
  id {PK}, token_hash TEXT UNIQUE NOT NULL, user_id BIGINT NOT NULL, created_at TEXT, expires_at TEXT);
CREATE TABLE IF NOT EXISTS api_keys (
  id {PK}, name TEXT, key_hash TEXT UNIQUE NOT NULL, prefix TEXT, active INTEGER DEFAULT 1,
  created_at TEXT, last_used_at TEXT, last_info TEXT);
CREATE TABLE IF NOT EXISTS settings (id {PK}, key TEXT UNIQUE NOT NULL, value TEXT);
CREATE TABLE IF NOT EXISTS categories (
  id {PK}, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL, parent_slug TEXT,
  keywords TEXT, phrases TEXT, negative TEXT, priority INTEGER DEFAULT 5, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS locations (
  id {PK}, name TEXT NOT NULL, kind TEXT DEFAULT 'municipio', parent TEXT, aliases TEXT,
  country TEXT DEFAULT 'ES', province TEXT, priority INTEGER DEFAULT 5, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS sources (
  id {PK}, name TEXT NOT NULL, connector TEXT NOT NULL, url TEXT, config TEXT,
  status TEXT DEFAULT 'identificado', active INTEGER DEFAULT 0, interval_minutes INTEGER,
  content_type TEXT, categories TEXT, access TEXT, method TEXT, auth_required TEXT,
  api_required TEXT, est_cost TEXT, restrictions TEXT, features TEXT, notes TEXT,
  last_run_at TEXT, last_success_at TEXT, last_error TEXT, consecutive_failures INTEGER DEFAULT 0,
  items_total INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS source_candidates (
  id {PK}, domain TEXT UNIQUE, url TEXT, title TEXT, snippet TEXT, found_by TEXT,
  status TEXT DEFAULT 'identificado', notes TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS opportunities (
  id {PK}, category_slug TEXT, subcategory_slug TEXT, service_label TEXT,
  intent TEXT, intent_conf REAL, urgency TEXT, title TEXT, text TEXT, text_norm TEXT, text_hash TEXT,
  author_name TEXT, author_url TEXT, phone TEXT, platform TEXT, platform_id TEXT,
  url TEXT, canonical_url TEXT, location_name TEXT, location_confidence REAL,
  published_at TEXT, published_raw TEXT, date_certainty TEXT, discovered_at TEXT, updated_at TEXT,
  score INTEGER, score_detail TEXT, class_conf REAL, class_method TEXT, language TEXT,
  status TEXT DEFAULT 'nova', seen INTEGER DEFAULT 0, duplicates_count INTEGER DEFAULT 0,
  source_id BIGINT);
CREATE INDEX IF NOT EXISTS ix_opp_cat ON opportunities(category_slug);
CREATE INDEX IF NOT EXISTS ix_opp_loc ON opportunities(location_name);
CREATE INDEX IF NOT EXISTS ix_opp_pub ON opportunities(published_at);
CREATE INDEX IF NOT EXISTS ix_opp_disc ON opportunities(discovered_at);
CREATE INDEX IF NOT EXISTS ix_opp_hash ON opportunities(text_hash);
CREATE INDEX IF NOT EXISTS ix_opp_phone ON opportunities(phone);
CREATE INDEX IF NOT EXISTS ix_opp_status ON opportunities(status);
CREATE TABLE IF NOT EXISTS opportunity_sources (
  id {PK}, opportunity_id BIGINT NOT NULL, source_id BIGINT, platform TEXT, platform_id TEXT,
  url TEXT, canonical_url TEXT, author_name TEXT, discovered_at TEXT);
CREATE INDEX IF NOT EXISTS ix_os_canon ON opportunity_sources(canonical_url);
CREATE INDEX IF NOT EXISTS ix_os_pid ON opportunity_sources(platform, platform_id);
CREATE INDEX IF NOT EXISTS ix_os_opp ON opportunity_sources(opportunity_id);
CREATE TABLE IF NOT EXISTS opportunity_history (
  id {PK}, opportunity_id BIGINT NOT NULL, at TEXT, event TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS ix_oh_opp ON opportunity_history(opportunity_id);
CREATE TABLE IF NOT EXISTS discards (
  id {PK}, source_id BIGINT, platform TEXT, url TEXT, title TEXT, excerpt TEXT,
  reason TEXT, detail TEXT, duplicate_of BIGINT, at TEXT);
CREATE INDEX IF NOT EXISTS ix_disc_reason ON discards(reason);
CREATE INDEX IF NOT EXISTS ix_disc_at ON discards(at);
CREATE TABLE IF NOT EXISTS search_runs (
  id {PK}, source_id BIGINT, started_at TEXT, finished_at TEXT, status TEXT, phase TEXT,
  fetched INTEGER DEFAULT 0, new_count INTEGER DEFAULT 0, merged INTEGER DEFAULT 0,
  discarded INTEGER DEFAULT 0, error TEXT);
CREATE INDEX IF NOT EXISTS ix_runs_src ON search_runs(source_id, started_at);
CREATE TABLE IF NOT EXISTS activity_log (
  id {PK}, at TEXT, level TEXT, module TEXT, message TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS ix_log_at ON activity_log(at);
CREATE TABLE IF NOT EXISTS fb_groups (
  id {PK}, name TEXT NOT NULL, url TEXT, group_id TEXT, membership TEXT DEFAULT 'membro',
  category_slug TEXT, region TEXT, active INTEGER DEFAULT 1, notes TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS automation_templates (
  id {PK}, kind TEXT DEFAULT 'post', name TEXT NOT NULL, text TEXT NOT NULL,
  category_slug TEXT, language TEXT DEFAULT 'es', active INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS automation_tasks (
  id {PK}, name TEXT NOT NULL, kind TEXT DEFAULT 'post', template_id BIGINT, group_ids TEXT,
  schedule TEXT, mode TEXT DEFAULT 'manual', active INTEGER DEFAULT 0,
  last_run_at TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS automation_actions (
  id {PK}, task_id BIGINT, group_id BIGINT, kind TEXT, text TEXT, mode TEXT,
  status TEXT DEFAULT 'pendente', executed_by TEXT, result TEXT, created_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS ix_act_status ON automation_actions(status);
CREATE TABLE IF NOT EXISTS feedback (
  id {PK}, label TEXT, category_slug TEXT, title TEXT, text TEXT, url TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS extension_events (
  id {PK}, api_key_id BIGINT, at TEXT, kind TEXT, detail TEXT);
"""


MIGRATIONS = ["ALTER TABLE fb_groups ADD COLUMN last_read_at TEXT",
              "ALTER TABLE fb_groups ADD COLUMN last_read_count INTEGER",
              "ALTER TABLE fb_groups ADD COLUMN deep_reads INTEGER DEFAULT 0",
              "ALTER TABLE fb_groups ADD COLUMN module TEXT DEFAULT 'servicos'",
              "ALTER TABLE sources ADD COLUMN module TEXT DEFAULT 'servicos'",
              "ALTER TABLE categories ADD COLUMN module TEXT DEFAULT 'servicos'",
              "ALTER TABLE opportunities ADD COLUMN module TEXT DEFAULT 'servicos'",
              "ALTER TABLE opportunities ADD COLUMN price INTEGER",
              "ALTER TABLE opportunities ADD COLUMN rooms INTEGER",
              "ALTER TABLE opportunities ADD COLUMN rental_term TEXT",
              "ALTER TABLE opportunities ADD COLUMN source_label TEXT",
              "CREATE INDEX IF NOT EXISTS ix_opp_module ON opportunities(module)"]


def init_schema():
    with connect() as con:
        cur = con.cursor()
        for stmt in [s.strip() for s in SCHEMA.split(";") if s.strip()]:
            cur.execute(stmt)
    for m in MIGRATIONS:  # colunas novas em bancos já existentes
        try:
            with connect() as con:
                con.cursor().execute(m)
        except Exception:
            pass


# ------------------------------------------------------------------ settings
def get_setting(key, default=None):
    r = one("SELECT value FROM settings WHERE key=?", (key,))
    return jload(r["value"], default) if r else default


def set_setting(key, value):
    v = json.dumps(value, ensure_ascii=False)
    if one("SELECT id FROM settings WHERE key=?", (key,)):
        execute("UPDATE settings SET value=? WHERE key=?", (v, key))
    else:
        execute("INSERT INTO settings(key, value) VALUES(?, ?)", (key, v))


def all_settings():
    return {r["key"]: jload(r["value"]) for r in query("SELECT key, value FROM settings")}


def log(level, module, message, detail=None):
    try:
        insert("activity_log", {"at": now_iso(), "level": level, "module": module,
                                "message": message[:500],
                                "detail": detail if isinstance(detail, str) else _enc(detail)})
    except Exception:
        pass
