"""Backup do sistema inteiro (SERVIA Home + SERVIA Serviços), para recomeçar do zero se o servidor pifar.

O .zip leva:
  codigo/      todo o código (sem venv e sem .git), com o .env (senhas e chaves)
  sistema/     os arquivos de serviço do Linux (serviia.service, serviia-home.service)
  dados/       home.db (cópia segura com o banco funcionando), o banco do SERVIA Serviços
               (pg_dump, se for PostgreSQL) e os demais arquivos da pasta data, fotos incluídas
  LEIA-ME.txt  como restaurar

Fica em data/backups (as últimas 7 cópias) para baixar no painel; todo dia às 6h (Espanha) é feito sozinho e,
se o envio para o Google Drive estiver ligado, vai também para a pasta do Drive, em partes de até 20 MB.
"""
import base64
import os
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

from . import config, db

BASE = config.BASE_DIR
OUT = BASE / "data" / "backups"
KEEP = 7
PART = 20 * 1024 * 1024
_LOCK = threading.Lock()

LEIA_ME = """BACKUP COMPLETO — SERVIA Home + SERVIA Serviços
Data: {when}

O QUE TEM AQUI
- codigo/   : o sistema inteiro (robô, site do cliente, painel), com o arquivo .env (senhas e chaves: guarde com cuidado)
- sistema/  : os serviços do Linux que ligam os dois robôs (portas 8000 e 8001)
- dados/    : home.db (anúncios, clientes, configurações do SERVIA Home), servicos.sql (banco do SERVIA Serviços,
              se existir) e as fotos dos anúncios (dados/media)

COMO RESTAURAR NUM SERVIDOR NOVO (Ubuntu)
1. Copie este .zip para o servidor e descompacte em /opt/serviia (ou na pasta que preferir).
2. Mova a pasta codigo/ para ser a pasta do sistema e a pasta dados/ para codigo/data/.
3. Rode o instalador: sudo bash install.sh   (instala Python, PostgreSQL e o serviço da porta 8000)
4. Banco do SERVIA Serviços: sudo -u postgres psql serviia < data/servicos.sql
5. Copie sistema/serviia-home.service para /etc/systemd/system/ e rode:
   sudo systemctl daemon-reload && sudo systemctl enable --now serviia serviia-home
6. Abra http://IP-DO-SERVIDOR:8001/admin e confira.

BACKUP EM PARTES (Google Drive)
Se o backup veio em partes (.zip.001, .zip.002, ...), baixe todas para a mesma pasta e abra a .001 com o 7-Zip:
ele junta as partes sozinho.
"""


def _stamp():
    from .dates import now_local
    return now_local().strftime("%Y-%m-%d_%H-%M")


def list_backups():
    OUT.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(OUT.glob("backup-completo-*.zip"), reverse=True):
        st = f.stat()
        out.append({"name": f.name, "size": st.st_size, "at": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="minutes")})
    return out


def _sqlite_copy(src, dest):
    """Cópia consistente de um SQLite em uso (API de backup do próprio SQLite)."""
    a = sqlite3.connect(str(src))
    b = sqlite3.connect(str(dest))
    with b:
        a.backup(b)
    a.close()
    b.close()


def _servicos_db_url():
    env = BASE / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    return ""


def make_backup(why="manual"):
    """Gera o .zip completo. Devolve o caminho."""
    with _LOCK:
        OUT.mkdir(parents=True, exist_ok=True)
        tmp = OUT / f".tmp-{secrets.token_hex(4)}"
        tmp.mkdir()
        name = f"backup-completo-{_stamp()}.zip"
        dest = OUT / name
        try:
            # bancos SQLite em uso: cópia segura
            data = BASE / "data"
            dbs = {}
            for f in data.glob("*.db"):
                c = tmp / f.name
                try:
                    _sqlite_copy(f, c)
                    dbs[f.name] = c
                except Exception:
                    pass
            # banco do SERVIA Serviços (PostgreSQL)
            pg = _servicos_db_url()
            sql = None
            if pg.startswith("postgres") and shutil.which("pg_dump"):
                sql = tmp / "servicos.sql"
                try:
                    with open(sql, "wb") as fh:
                        subprocess.run(["pg_dump", "--no-owner", "--no-privileges", pg], stdout=fh, stderr=subprocess.DEVNULL,
                                       timeout=900, check=True)
                except Exception:
                    sql = None
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                z.writestr("LEIA-ME.txt", LEIA_ME.format(when=_stamp().replace("_", " ")))
                # código (sem venv, .git, caches e sem a pasta data, que vai em dados/)
                skip = {"venv", ".git", "__pycache__", "data", "node_modules", ".pytest_cache"}
                for root, dirs, files in os.walk(BASE):
                    dirs[:] = [d for d in dirs if d not in skip]
                    for fn in files:
                        p = Path(root) / fn
                        z.write(p, "codigo/" + str(p.relative_to(BASE)))
                # serviços do Linux
                for unit in ("serviia.service", "serviia-home.service"):
                    u = Path("/etc/systemd/system") / unit
                    if u.exists():
                        z.write(u, f"sistema/{unit}")
                # dados
                for n, c in dbs.items():
                    z.write(c, f"dados/{n}")
                if sql and sql.exists() and sql.stat().st_size:
                    z.write(sql, "dados/servicos.sql")
                for root, dirs, files in os.walk(data):
                    dirs[:] = [d for d in dirs if d not in ("backups",)]
                    for fn in files:
                        p = Path(root) / fn
                        if p.suffix in (".db", ".db-wal", ".db-shm", ".db-journal") and p.parent == data:
                            continue
                        comp = zipfile.ZIP_STORED if p.suffix.lower() in (".jpg", ".jpeg", ".webp", ".png", ".zip") else zipfile.ZIP_DEFLATED
                        z.write(p, "dados/" + str(p.relative_to(data)), compress_type=comp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # guarda só as últimas 7
        for old in list_backups()[KEEP:]:
            try:
                (OUT / old["name"]).unlink()
            except OSError:
                pass
        db.set_setting("backup_last", {"name": name, "at": db.now_iso(), "size": dest.stat().st_size, "why": why})
        db.log("info", "backup", f"Backup completo feito ({why}): {name} ({dest.stat().st_size // (1024 * 1024)} MB)")
        return dest


def send_to_drive(path):
    """Manda o .zip para o Google Drive pelo Apps Script do dono (em partes de até 20 MB)."""
    import requests
    url = (db.get_setting("backup_drive_url") or "").strip()
    token = db.get_setting("backup_drive_token") or ""
    if not url:
        return {"ok": False, "error": "envio para o Drive não configurado"}
    size = path.stat().st_size
    total = max(1, -(-size // PART))
    folder = path.stem.replace("backup-completo-", "backup completo ").replace("_", " ")
    with open(path, "rb") as fh:
        for i in range(total):
            chunk = fh.read(PART)
            name = path.name if total == 1 else f"{path.name}.{i + 1:03d}"
            body = {"token": token, "folder": folder, "name": name, "part": i + 1, "total": total,
                    "data": base64.b64encode(chunk).decode()}
            last = None
            for attempt in range(3):
                try:
                    r = requests.post(url, json=body, timeout=600)
                    last = r.text[:300]
                    if r.status_code == 200 and '"ok":true' in r.text.replace(" ", ""):
                        break
                except Exception as e:
                    last = str(e)[:200]
                time.sleep(10 * (attempt + 1))
            else:
                db.set_setting("backup_drive_last", {"ok": False, "at": db.now_iso(), "error": last})
                db.log("error", "backup", f"Falha ao enviar o backup para o Drive (parte {i + 1}/{total})", last)
                return {"ok": False, "error": last}
    db.set_setting("backup_drive_last", {"ok": True, "at": db.now_iso(), "name": path.name, "parts": total})
    db.log("info", "backup", f"Backup enviado para o Google Drive: {path.name} ({total} parte(s))")
    return {"ok": True, "parts": total}


def run(why="manual", drive=True):
    p = make_backup(why)
    if drive and db.get_setting("backup_drive_url"):
        send_to_drive(p)
    return p


def _loop():
    """Todo dia no horário do backup (6h da Espanha): backup completo + envio para o Drive."""
    from .dates import now_local
    while True:
        try:
            if db.get_setting("backup_auto", True):
                t = db.get_setting("backup_time") or "06:00"
                h, m = [int(x) for x in str(t).split(":")[:2]]
                now = now_local()
                slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
                key = slot.strftime("%Y-%m-%d")
                if slot <= now and (db.get_setting("backup_last_day") or "") < key:
                    db.set_setting("backup_last_day", key)
                    run("automático")
        except Exception as e:
            try:
                db.log("error", "backup", "Erro no backup automático", repr(e))
            except Exception:
                pass
        time.sleep(300)


def start():
    if not db.get_setting("backup_drive_token"):
        db.set_setting("backup_drive_token", secrets.token_urlsafe(24))
    if db.get_setting("backup_last_day") is None:
        from .dates import now_local
        db.set_setting("backup_last_day", now_local().strftime("%Y-%m-%d") if now_local().hour >= 6 else "")
    threading.Thread(target=_loop, daemon=True, name="backup").start()


APPS_SCRIPT = r"""// SERVIA Home — recebe os backups do servidor e guarda no Google Drive.
// Pasta: claude / SERVIA Home Backup / Backup do sistema inteiro / <data e hora>
// Guarda as últimas 7 cópias (as mais antigas vão para a lixeira).
const TOKEN = "__TOKEN__";
const PASTAS = ["claude", "SERVIA Home Backup", "Backup do sistema inteiro"];
const MANTER = 7;

function pasta_(nomes) {
  let it = DriveApp.getRootFolder().getFoldersByName(nomes[0]);
  let p = null;
  if (it.hasNext()) p = it.next();
  else {
    const busca = DriveApp.getFoldersByName(nomes[0]);
    p = busca.hasNext() ? busca.next() : DriveApp.getRootFolder().createFolder(nomes[0]);
  }
  for (let i = 1; i < nomes.length; i++) {
    let alvo = null;
    const sub = p.getFolders();
    const quero = nomes[i].toLowerCase().replace(/[^a-z0-9]/g, "");
    while (sub.hasNext()) {
      const f = sub.next();
      if (f.getName().toLowerCase().replace(/[^a-z0-9]/g, "") === quero) { alvo = f; break; }
    }
    p = alvo || p.createFolder(nomes[i]);
  }
  return p;
}

function doPost(e) {
  try {
    const b = JSON.parse(e.postData.contents);
    if (b.token !== TOKEN) return resp_({ok: false, error: "token"});
    const raiz = pasta_(PASTAS);
    const it = raiz.getFoldersByName(b.folder);
    const destino = it.hasNext() ? it.next() : raiz.createFolder(b.folder);
    const blob = Utilities.newBlob(Utilities.base64Decode(b.data), "application/octet-stream", b.name);
    const velhos = destino.getFilesByName(b.name);
    while (velhos.hasNext()) velhos.next().setTrashed(true);
    destino.createFile(blob);
    if (b.part === b.total) limpa_(raiz);
    return resp_({ok: true});
  } catch (err) {
    return resp_({ok: false, error: String(err)});
  }
}

function limpa_(raiz) {
  const fs = [];
  const it = raiz.getFolders();
  while (it.hasNext()) { const f = it.next(); if (/^backup completo /i.test(f.getName())) fs.push(f); }
  fs.sort((a, b) => b.getName().localeCompare(a.getName()));
  fs.slice(MANTER).forEach(f => f.setTrashed(true));
}

function resp_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

// Rode esta função uma vez (botão ▶ Executar) para o Google pedir a permissão do Drive.
function testar() {
  pasta_(PASTAS);
  Logger.log("Pasta pronta: " + PASTAS.join(" / "));
}
"""


def apps_script():
    return APPS_SCRIPT.replace("__TOKEN__", db.get_setting("backup_drive_token") or "")
