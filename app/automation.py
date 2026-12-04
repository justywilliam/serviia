"""Automação do Facebook — módulo separado do motor de pesquisa.
Rotinas (tarefas) geram ações por grupo nos horários configurados.
Modos de execução:
  - extension: a extensão abre o grupo e prepara a publicação/comentário no navegador logado;
  - api: publica via Graph API (páginas/grupos onde houver permissão e token);
  - manual: o painel mostra o texto pronto + link do grupo para executar à mão."""
import random
import re
from datetime import datetime, timedelta

import requests

from . import config, db
from .dates import TZ, now_local

STATUS = ["pendente", "em_execucao", "aguardando_confirmacao", "executada", "falha", "cancelada"]


def render(text, group=None):
    """Variáveis {grupo} {regiao} e variações {a|b|c} para não repetir o mesmo texto idêntico."""
    t = text.replace("{grupo}", (group or {}).get("name", "")).replace("{regiao}", (group or {}).get("region") or "")
    return re.sub(r"\{([^{}]*\|[^{}]*)\}", lambda m: random.choice(m.group(1).split("|")), t)


def _times_due(schedule, last_run_iso, now):
    sch = db.jload(schedule, {}) or {}
    days = sch.get("days", [0, 1, 2, 3, 4, 5, 6])
    if now.weekday() not in days:
        return False
    last = datetime.fromisoformat(last_run_iso).astimezone(TZ) if last_run_iso else None
    for t in sch.get("times", []):
        h, m = map(int, t.split(":"))
        slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if slot <= now < slot + timedelta(hours=2) and (not last or last < slot):
            return True
    return False


def generate_actions(task, manual=False):
    tpl = db.one("SELECT * FROM automation_templates WHERE id=?", (task["template_id"],))
    if not tpl:
        db.log("warn", "automacao", f"Tarefa {task['name']} sem modelo")
        return 0
    gids = db.jload(task["group_ids"], []) or []
    n = 0
    for gid in gids:
        g = db.one("SELECT * FROM fb_groups WHERE id=? AND active=1", (gid,))
        if not g:
            continue
        mode = task["mode"]
        # grupos de terceiros nunca recebem publicação automática por API
        if mode == "api" and g["membership"] == "terceiro":
            mode = "extension"
        db.insert("automation_actions", {"task_id": task["id"], "group_id": gid, "kind": task["kind"],
                                         "text": render(tpl["text"], g), "mode": mode, "status": "pendente",
                                         "created_at": db.now_iso(), "updated_at": db.now_iso()})
        n += 1
    db.update("automation_tasks", task["id"], {"last_run_at": db.now_iso()})
    db.log("info", "automacao", f"Tarefa '{task['name']}': {n} ações criadas" + (" (manual)" if manual else ""))
    return n


def execute_api(action):
    g = db.one("SELECT * FROM fb_groups WHERE id=?", (action["group_id"],))
    tok = config.META_ACCESS_TOKEN
    if not tok or not g or not g["group_id"]:
        db.update("automation_actions", action["id"], {"mode": "extension", "updated_at": db.now_iso(),
                                                       "result": "Sem token/ID — enviado para a extensão"})
        return
    try:
        r = requests.post(f"https://graph.facebook.com/{config.META_GRAPH_VERSION}/{g['group_id']}/feed",
                          data={"message": action["text"], "access_token": tok}, timeout=30)
        ok = r.status_code == 200
        db.update("automation_actions", action["id"], {
            "status": "executada" if ok else "falha", "executed_by": "api", "result": r.text[:500],
            "updated_at": db.now_iso()})
    except Exception as e:
        db.update("automation_actions", action["id"], {"status": "falha", "result": repr(e)[:500],
                                                       "updated_at": db.now_iso()})


def tick():
    if not db.get_setting("automation_enabled", False):
        return
    now = now_local()
    for t in db.query("SELECT * FROM automation_tasks WHERE active=1"):
        if _times_due(t["schedule"], t["last_run_at"], now):
            generate_actions(t)
    for a in db.query("SELECT * FROM automation_actions WHERE status='pendente' AND mode='api' LIMIT 20"):
        execute_api(a)
