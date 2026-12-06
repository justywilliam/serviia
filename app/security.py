"""Segurança do login do painel: bloqueio depois de muitas senhas erradas e alerta por e-mail.

- 10 senhas erradas (do mesmo endereço) em 15 min → esse endereço fica bloqueado por 15 min
- 30 senhas erradas para o mesmo usuário (de qualquer lugar) → o usuário fica bloqueado por 15 min
- no bloqueio, manda um alerta para os e-mails do administrador (via Resend, quando configurado)
"""
import threading
from datetime import datetime, timedelta, timezone

from . import db

MAX_IP = 10
MAX_USER = 30
WINDOW_MIN = 15
LOCK_MIN = 15
_LOCK = threading.Lock()


def client_ip(request):
    h = request.headers
    return (h.get("cf-connecting-ip") or (h.get("x-forwarded-for") or "").split(",")[0].strip()
            or (request.client.host if request.client else "?"))


def _now():
    return datetime.now(timezone.utc)


def _state():
    return db.get_setting("login_fails") or {}


def locked(ip, username):
    """Devolve quantos minutos faltam se estiver bloqueado; senão 0."""
    st = _state()
    now = _now().isoformat()
    for key in (f"ip:{ip}", f"user:{(username or '').lower()}"):
        e = st.get(key) or {}
        if e.get("until") and e["until"] > now:
            left = datetime.fromisoformat(e["until"]) - _now()
            return max(1, int(left.total_seconds() // 60) + 1)
    return 0


def failed(ip, username, request=None):
    with _LOCK:
        st = _state()
        now = _now()
        cut = (now - timedelta(minutes=WINDOW_MIN)).isoformat()
        # limpa o que já passou
        st = {k: v for k, v in st.items() if (v.get("until") or "") > now.isoformat() or (v.get("last") or "") > cut}
        alerts = []
        for key, mx in ((f"ip:{ip}", MAX_IP), (f"user:{(username or '').lower()}", MAX_USER)):
            e = st.get(key) or {"n": 0}
            if (e.get("last") or "") < cut:
                e = {"n": 0}
            e["n"] = e.get("n", 0) + 1
            e["last"] = now.isoformat()
            if e["n"] >= mx and not ((e.get("until") or "") > now.isoformat()):
                e["until"] = (now + timedelta(minutes=LOCK_MIN)).isoformat()
                e["n"] = 0
                alerts.append(key)
            st[key] = e
        db.set_setting("login_fails", st)
    for key in alerts:
        what = "endereço " + key[3:] if key.startswith("ip:") else "usuário " + key[5:]
        msg = (f"Alguém errou a senha do painel SERVIA Home {MAX_IP if key.startswith('ip:') else MAX_USER} vezes. "
               f"O {what} ficou bloqueado por {LOCK_MIN} minutos.\n\n"
               f"Usuário tentado: {username or '(vazio)'}\nEndereço (IP): {ip}\n"
               f"Quando: {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M')} (UTC)\n"
               f"Navegador: {(request.headers.get('user-agent') if request else '') or '?'}\n"
               f"País (Cloudflare): {(request.headers.get('cf-ipcountry') if request else '') or '?'}\n\n"
               "Se foi você, pode ignorar. Se não foi, troque a senha no painel (menu Segurança).")
        db.log("warn", "seguranca", f"Login bloqueado por {LOCK_MIN} min ({what}) depois de várias senhas erradas")
        threading.Thread(target=send_alert, args=("⚠️ SERVIA Home: tentativas de senha erradas", msg), daemon=True).start()


def succeeded(ip, username):
    with _LOCK:
        st = _state()
        st.pop(f"ip:{ip}", None)
        db.set_setting("login_fails", st)


def send_alert(subject, text):
    """Manda o alerta para os e-mails do administrador. Sem chave do Resend, fica só no histórico."""
    import requests
    key = (db.get_setting("resend_api_key") or "").strip()
    to = [e for e in (db.get_setting("alert_emails") or []) if "@" in e]
    if not key or not to:
        db.log("info", "seguranca", "Alerta por e-mail não enviado (envio de e-mail ainda não configurado)", subject)
        return False
    sender = db.get_setting("alert_from") or "SERVIA Home <alertas@serviahome.com>"
    try:
        r = requests.post("https://api.resend.com/emails", timeout=20,
                          headers={"Authorization": f"Bearer {key}"},
                          json={"from": sender, "to": to, "subject": subject, "text": text})
        if r.status_code >= 300:
            db.log("error", "seguranca", "Falha ao mandar o alerta por e-mail", r.text[:300])
            return False
        return True
    except Exception as e:
        db.log("error", "seguranca", "Falha ao mandar o alerta por e-mail", repr(e))
        return False


def strong(pw):
    import re
    return bool(len(pw) >= 10 and re.search(r"[a-zA-Z]", pw) and re.search(r"\d", pw)
                and re.search(r"[^a-zA-Z0-9]", pw))
