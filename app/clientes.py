"""SERVIA Home — clientes (quem paga para ver os anúncios).
Cadastro → fica "pendiente" → o administrador aprova no painel (depois do pagamento) → o cliente vê os anúncios.
Sessão própria (cookie sh_cliente), separada dos usuários do painel administrativo."""
import hashlib
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route

from . import auth, config, db
from .dates import start_of_day_utc

COOKIE = "sh_cliente"
SESSION_DAYS = 30
STATUS = ("pendiente", "aprobado", "rechazado", "bloqueado")
SUPPORT_WHATSAPP = "34622818963"

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS clients (
      id {PK}, name TEXT NOT NULL, phone TEXT, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
      status TEXT DEFAULT 'pendiente', notes TEXT, created_at TEXT, approved_at TEXT, last_login TEXT)""",
    """CREATE TABLE IF NOT EXISTS client_sessions (
      id {PK}, token_hash TEXT UNIQUE NOT NULL, client_id BIGINT NOT NULL, created_at TEXT, expires_at TEXT)""",
    # aviso do cliente: "este imóvel já foi alugado" (1 por cliente por anúncio)
    """CREATE TABLE IF NOT EXISTS rental_reports (
      id {PK}, opportunity_id BIGINT NOT NULL, client_id BIGINT NOT NULL, at TEXT, UNIQUE(opportunity_id, client_id))""",
]
REF_SCHEMA = """CREATE TABLE IF NOT EXISTS referrers (
      id {PK}, name TEXT NOT NULL, email TEXT, code TEXT NOT NULL UNIQUE, active INTEGER DEFAULT 1,
      points INTEGER DEFAULT 0, total INTEGER DEFAULT 0, last_reset_at TEXT, created_at TEXT)"""
REF_COOKIE = "sh_ref"
REF_DAYS = 60
REF_BASE = 11000          # código que o cliente vê: Ref. 11000 + id
HIDDEN = ("arquivada", "alugada", "alugada_auto", "revisao")   # anúncios que o cliente não vê mais


def ref_of(oid):
    return REF_BASE + int(oid)


def init_schema():
    with db.connect() as con:
        cur = con.cursor()
        for stmt in SCHEMA + [REF_SCHEMA]:
            cur.execute(stmt.format(PK=db.PK))
    for m in ("ALTER TABLE clients ADD COLUMN expires_at TEXT", "ALTER TABLE clients ADD COLUMN plan_months INTEGER",
              "ALTER TABLE opportunities ADD COLUMN images TEXT",          # fotos escolhidas (até 2), servidas por /media
              "ALTER TABLE opportunities ADD COLUMN third_party INTEGER",  # 1 = sem telefone: vai para "Anuncios de terceros"
              "ALTER TABLE opportunities ADD COLUMN reviewed_at TEXT",
              "ALTER TABLE clients ADD COLUMN referrer_id INTEGER",       # indicador (convite) que trouxe o cliente
              "ALTER TABLE clients ADD COLUMN ref_counted INTEGER"):      # 1 = já somou ponto ao indicador (só na 1ª aprovação)
        try:
            with db.connect() as con:
                con.cursor().execute(m)
        except Exception:
            pass


# ---------------------------------------------------------------- mensalidade (acesso por meses)
def add_months(start, months):
    """5/dez + 1 mês = 5/jan; 31/jan + 1 mês = 28/fev. O acesso vale até o fim desse dia (horário da Espanha)."""
    import calendar
    from .dates import TZ
    d = start.astimezone(TZ)
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return d.replace(year=y, month=m, day=day, hour=23, minute=59, second=59, microsecond=0)


def updates_per_day(c):
    """Quantas atualizações por dia o plano do cliente dá (1 ou 3), conforme os planos de Configurações."""
    plans = db.get_setting("home_plans") or []
    pm = int((c or {}).get("plan_months") or 0)
    for p_ in plans:
        if int(p_.get("meses", 0)) == pm:
            return int(p_.get("actualizaciones") or 3)
    return 3


def basic_cutoff(c):
    """Plano de 1 atualização/dia: horário-limite (UTC) dos anúncios que ele pode ver — o último corte diário que já passou."""
    if updates_per_day(c) != 1:
        return None
    from .dates import TZ
    try:
        h, m = [int(x) for x in str(db.get_setting("home_basic_cutoff", "12:00")).split(":")[:2]]
    except ValueError:
        h, m = 12, 0
    now = datetime.now(TZ)
    cut = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if cut > now:
        cut -= timedelta(days=1)
    return cut.astimezone(timezone.utc).isoformat()


def effective_status(c):
    """aprobado com a data passada = vencido (não vê mais os anúncios)."""
    if c and c.get("status") == "aprobado" and c.get("expires_at") and c["expires_at"] < datetime.now(timezone.utc).isoformat():
        return "vencido"
    return c.get("status") if c else None


def J(data, status=200):
    return JSONResponse(data, status_code=status)


async def body(request):
    try:
        return await request.json()
    except Exception:
        return {}


def _h(token):
    return hashlib.sha256((config.SECRET_KEY + "cli:" + token).encode()).hexdigest()


# ---------------------------------------------------------------- validação
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def password_problems(pw):
    """Contraseña fuerte: 8+ caracteres, mayúscula, minúscula, número y símbolo."""
    probs = []
    if len(pw or "") < 8:
        probs.append("min8")
    if not re.search(r"[A-Z]", pw or ""):
        probs.append("mayus")
    if not re.search(r"[a-z]", pw or ""):
        probs.append("minus")
    if not re.search(r"\d", pw or ""):
        probs.append("numero")
    if not re.search(r"[^A-Za-z0-9]", pw or ""):
        probs.append("simbolo")
    return probs


def clean_phone(p):
    d = re.sub(r"[^\d+]", "", p or "")
    return d if len(re.sub(r"\D", "", d)) >= 9 else None


# limite simples contra tentativas repetidas (por IP)
_ATTEMPTS = {}


def _too_many(ip, limit=10, window=900):
    now = time.time()
    lst = [t for t in _ATTEMPTS.get(ip, []) if now - t < window]
    _ATTEMPTS[ip] = lst
    return len(lst) >= limit


def _fail(ip):
    _ATTEMPTS.setdefault(ip, []).append(time.time())


# ---------------------------------------------------------------- sessão
def client_from_request(request):
    tok = request.cookies.get(COOKIE)
    if not tok:
        return None
    s = db.one("SELECT * FROM client_sessions WHERE token_hash=?", (_h(tok),))
    if not s or s["expires_at"] < datetime.now(timezone.utc).isoformat():
        return None
    c = db.one("SELECT id, name, phone, email, status, created_at, expires_at, plan_months FROM clients WHERE id=?", (s["client_id"],))
    if c:
        c["status"] = effective_status(c)
        c["support"] = SUPPORT_WHATSAPP
        c["updates_per_day"] = updates_per_day(c)
    return c


def need_client(fn):
    async def wrapper(request: Request):
        c = client_from_request(request)
        if not c:
            return J({"error": "no_auth"}, 401)
        if c["status"] != "aprobado":
            return J({"error": c["status"]}, 403)
        request.state.client = c
        return await fn(request)
    return wrapper


def _new_session(cid):
    tok = secrets.token_urlsafe(32)
    exp = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
    db.insert("client_sessions", {"token_hash": _h(tok), "client_id": cid, "created_at": db.now_iso(), "expires_at": exp})
    return tok


def _with_cookie(data, tok):
    r = J(data)
    r.set_cookie(COOKIE, tok, httponly=True, samesite="lax", max_age=SESSION_DAYS * 86400)
    return r


# ---------------------------------------------------------------- rotas do cliente
async def register(request):
    ip = request.client.host if request.client else "?"
    if _too_many(ip, limit=8):
        return J({"error": "demasiados_intentos"}, 429)
    b = await body(request)
    name = " ".join((b.get("nombre") or "").split())[:120]
    email = (b.get("email") or "").strip().lower()[:160]
    phone = clean_phone(b.get("telefono"))
    pw = b.get("password") or ""
    errs = {}
    if len(name) < 5 or " " not in name:
        errs["nombre"] = "nombre_completo"
    if not EMAIL_RE.match(email):
        errs["email"] = "email_invalido"
    if not phone:
        errs["telefono"] = "telefono_invalido"
    probs = password_problems(pw)
    if probs:
        errs["password"] = probs
    ref = None
    code = norm_code(b.get("codigo"))
    if code:
        ref = db.one("SELECT id, code FROM referrers WHERE UPPER(code)=? AND active=1", (code.upper(),))
        if not ref:
            errs["codigo"] = "codigo_invalido"
    if errs:
        return J({"error": "codigo_invalido" if list(errs) == ["codigo"] else "datos_invalidos", "fields": errs}, 400)
    if db.one("SELECT id FROM clients WHERE email=?", (email,)):
        _fail(ip)
        return J({"error": "email_existe"}, 409)
    cid = db.insert("clients", {"name": name, "email": email, "phone": phone, "password_hash": auth.hash_password(pw),
                                "status": "pendiente", "created_at": db.now_iso(),
                                "referrer_id": ref["id"] if ref else None})
    db.log("info", "clientes", f"Novo cadastro de cliente: {name} ({email}){' — convite ' + code if ref else ''} — aguardando aprovação")
    return _with_cookie({"ok": True, "status": "pendiente"}, _new_session(cid))


async def login(request):
    ip = request.client.host if request.client else "?"
    if _too_many(ip):
        return J({"error": "demasiados_intentos"}, 429)
    b = await body(request)
    c = db.one("SELECT * FROM clients WHERE email=?", ((b.get("email") or "").strip().lower(),))
    if not c or not auth.check_password(b.get("password") or "", c["password_hash"]):
        _fail(ip)
        return J({"error": "credenciales"}, 401)
    if c["status"] in ("bloqueado", "rechazado"):
        return J({"error": c["status"]}, 403)
    db.update("clients", c["id"], {"last_login": db.now_iso()})
    return _with_cookie({"ok": True, "status": effective_status(c)}, _new_session(c["id"]))


async def logout(request):
    tok = request.cookies.get(COOKIE)
    if tok:
        db.execute("DELETE FROM client_sessions WHERE token_hash=?", (_h(tok),))
    r = J({"ok": True})
    r.delete_cookie(COOKIE)
    return r


async def me(request):
    c = client_from_request(request)
    if not c:
        return J({"error": "no_auth"}, 401)
    return J(c)


async def cities(request):
    from .home import cities_for_panel
    return J(cities_for_panel())


async def plans(request):
    """Planos e preços (públicos, para a página inicial)."""
    return J(plans_data())


def plans_data():
    from .seed import HOME_SETTINGS
    pl = db.get_setting("home_plans") or HOME_SETTINGS["home_plans"]
    base = next((p_["precio"] for p_ in pl if int(p_.get("meses", 0)) == 1), None)
    out = []
    for p_ in pl:
        m, pr = int(p_["meses"]), float(p_["precio"])
        full = base * m if base else None
        out.append({"meses": m, "precio": pr, "por_mes": round(pr / m, 2), "sin_descuento": full,
                    "actualizaciones": int(p_.get("actualizaciones") or 3),
                    "descuento": int((1 - pr / full) * 100) if full and full > pr else 0, "destacado": bool(p_.get("destacado"))})
    return {"planes": out, "promo": db.get_setting("home_promo_label", ""),
            "pagos": db.get_setting("home_payments") or HOME_SETTINGS["home_payments"], "whatsapp": SUPPORT_WHATSAPP}


async def opinions(request):
    """Depoimentos de clientes. Ficam escondidos do público até o administrador ligar 'Mostrar depoimentos'
    (depois da autorização dos clientes). Com ?preview=1 dá para ver o esboço antes."""
    show = bool(db.get_setting("home_show_testimonials", False))
    if not show and request.query_params.get("preview") != "1":
        return J({"items": []})
    return J({"items": db.get_setting("home_testimonials") or [], "preview": not show})


TYPES = {"habitacion": ["home-quarto"], "estudio": ["home-estudio"], "1": ["home-1"], "2": ["home-2"],
         "3": ["home-3"], "4": ["home-4"], "piso": ["home-outros"]}


@need_client
async def listings(request):
    """Anúncios para o cliente: só particulares com telefone, texto original (em espanhol), sem link."""
    from .home import city_label
    p = request.query_params
    hidden = ",".join("?" * len(HIDDEN))
    terceros = p.get("lista") == "terceros"
    contact = ("COALESCE(third_party,0)=1 AND url IS NOT NULL" if terceros else "phone IS NOT NULL AND phone<>''")
    where = ["COALESCE(module,'servicos')='home'", contact, f"COALESCE(status,'nova') NOT IN ({hidden})",
             "id NOT IN (SELECT opportunity_id FROM rental_reports WHERE client_id=?)"]
    args = list(HIDDEN) + [request.state.client["id"]]
    ref = re.sub(r"\D", "", p.get("ref") or "")
    if ref:   # busca pelo código: mostra o anúncio mesmo que seja mais antigo
        where.append("id=?")
        args.append(int(ref) - REF_BASE)
    else:
        where.append("(published_at>=? OR (published_at IS NULL AND discovered_at>=?))")
        since = start_of_day_utc(int(p.get("dias") or 14) - 1).isoformat()
        args += [since, since]
    if p.get("ciudad"):
        where.append("location_name=?")
        args.append(p["ciudad"])
    if p.get("tipo") in TYPES:
        cats = TYPES[p["tipo"]]
        where.append(f"category_slug IN ({','.join('?' * len(cats))})")
        args += cats
    if (p.get("precio_max") or "").isdigit():
        where.append("price IS NOT NULL AND price<=?")
        args.append(int(p["precio_max"]))
    if p.get("q"):
        where.append("LOWER(text) LIKE ?")
        args.append(f"%{p['q'].lower()[:60]}%")
    w = " AND ".join(where)
    size = 30
    page = max(1, int(p.get("page") or 1))
    order = {"precio_asc": "price IS NULL, price ASC", "precio_desc": "price IS NULL, price DESC"}.get(
        p.get("orden"), "COALESCE(published_at, discovered_at) DESC")
    total = db.scalar(f"SELECT COUNT(*) AS n FROM opportunities WHERE {w}", args)
    rows = db.query(f"SELECT id, category_slug, location_name, price, rooms, rental_term, text, phone, author_name, "
                    f"images, url, third_party, platform, published_at, discovered_at FROM opportunities WHERE {w} "
                    f"ORDER BY {order} LIMIT ? OFFSET ?", args + [size, (page - 1) * size])
    for r in rows:
        r["ref"] = ref_of(r["id"])
        loc = r.pop("location_name")
        r["ciudad"] = city_label(loc)
        r["images"] = db.jload(r.get("images"), []) or []
        # anúncio com telefone vindo de portal com marca d'água (idealista): mostra a imagem da cidade com a logo SERVIA Home
        if not r.get("third_party") and r["images"]:
            # teste: fotos reais com a logo SERVIA Home no meio, em TODOS os sites (Wallapop também traz fotos
            # copiadas do idealista ou com marca de empresa, sempre no centro da foto)
            r["logo_over"] = True
        elif not r.get("third_party") and "idealista" in (r.get("platform") or ""):
            # idealista ainda sem foto baixada: mostra a imagem da cidade
            r["images"] = [city_image(loc)]
            r["illus"] = True
        if not r.get("third_party"):
            r["url"] = None           # anúncio com telefone: o cliente não vê o link de origem
        # o cliente não vê há quanto tempo foi publicado (evita corrida ao mesmo proprietário)
        r.pop("published_at", None)
        r.pop("discovered_at", None)
        r["text"] = clean_text(r["text"])
        # só o primeiro nome de quem anunciou
        r["author_name"] = (r["author_name"] or "").split(" ")[0][:30] or None
    return J({"total": total, "page": page, "size": size, "items": rows})


@need_client
async def report_rented(request):
    """Cliente avisa que o imóvel já foi alugado. Some para ele na hora; com N avisos de clientes diferentes,
    sai para todos (fica esperando o administrador confirmar)."""
    oid = int(request.path_params["id"])
    o = db.one("SELECT id, status FROM opportunities WHERE id=? AND COALESCE(module,'servicos')='home'", (oid,))
    if not o:
        return J({"error": "no_existe"}, 404)
    cid = request.state.client["id"]
    if request.state.client.get("email") == PREVIEW_EMAIL:   # visão do administrador não conta como aviso
        return J({"ok": True, "reports": 0})
    if not db.one("SELECT id FROM rental_reports WHERE opportunity_id=? AND client_id=?", (oid, cid)):
        db.insert("rental_reports", {"opportunity_id": oid, "client_id": cid, "at": db.now_iso()})
    n = db.scalar("SELECT COUNT(*) AS n FROM rental_reports WHERE opportunity_id=?", (oid,))
    limit = int(db.get_setting("home_rented_threshold", 5) or 5)
    if n >= limit and (o["status"] or "nova") not in HIDDEN:
        db.update("opportunities", oid, {"status": "alugada_auto", "updated_at": db.now_iso()})
        db.log("info", "clientes", f"Anúncio Ref. {ref_of(oid)} saiu do site: {n} clientes avisaram que já foi alugado")
    return J({"ok": True, "reports": n})


_CITY_IMG = {"Madrid": "madrid", "Barcelona": "barcelona", "Valencia": "valencia", "Málaga": "malaga", "Sevilla": "sevilla",
             "Alicante": "alicante", "Murcia": "murcia", "Zaragoza": "zaragoza", "Granada": "granada",
             "Palma de Mallorca": "palma"}


def city_image(loc):
    """Imagem ilustrativa: a montagem da cidade principal; pueblos (e cidade desconhecida) usam a da Espanha."""
    return f"/static/img/cidades/{_CITY_IMG.get(loc or '', 'espana')}.jpg"


_AGE = re.compile(r"\b(publicado|actualizado|anunciado)\s+(hoy|ayer|anteayer|hace\s+[^\n.,;]{1,25})|\bhace\s+\d+\s+(minutos?|horas?|d[ií]as?|semanas?|mes(es)?)\b", re.I)


def clean_text(t):
    """Texto para o cliente: sem o contador de fotos do portal ("1/ 12"), sem telefone repetido e sem a idade do anúncio."""
    t = re.sub(r"\n?Tel[eé]fono: [^\n]*", "", t or "")
    t = _AGE.sub("", t)
    t = re.sub(r"\s+\d{1,2}\s+(minutos?|horas?|d[ií]as?)\s*$", "", t, flags=re.I | re.M)   # "3 horas" no fim do cartão
    lines = [l.strip() for l in t.split("\n")]
    # restos da página do portal (contador de fotos do Wallapop, "Vendido por:")
    lines = [l for l in lines if not re.fullmatch(r"(image|imagen|foto)\s+\d+\s+(of|de)\s+\d+|vendido por:?", l, re.I)]
    while lines and re.fullmatch(r"\d{1,3}\s*/?\s*(\d{1,3})?|", lines[0]):
        lines.pop(0)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# ---------------------------------------------------------------- administrador
def _admin(request):
    u = auth.user_from_session(request.cookies.get("sv_session"))
    return u if u and u["role"] == "admin" else None


PREVIEW_EMAIL = "vista-previa@servia.local"


async def admin_preview(request):
    """Administrador logado abre o portal exatamente como um cliente aprovado vê (cliente interno, fora da lista)."""
    if not _admin(request):
        return RedirectResponse("/admin", 303)
    c = db.one("SELECT id FROM clients WHERE email=?", (PREVIEW_EMAIL,))
    exp = (datetime.now(timezone.utc) + timedelta(days=3650)).isoformat()
    if c:
        cid = c["id"]
        db.execute("UPDATE clients SET status='aprobado', expires_at=? WHERE id=?", (exp, cid))
    else:
        cid = db.insert("clients", {"name": "Vista previa (administrador)", "email": PREVIEW_EMAIL, "phone": "",
                                    "password_hash": auth.hash_password(secrets.token_urlsafe(24)), "status": "aprobado",
                                    "created_at": db.now_iso(), "expires_at": exp})
    r = RedirectResponse("/", 303)
    r.set_cookie(COOKIE, _new_session(cid), httponly=True, samesite="lax", max_age=SESSION_DAYS * 86400)
    return r


async def admin_list(request):
    if not _admin(request):
        return J({"error": "sem permissão"}, 403)
    rows = db.query("SELECT c.id, c.name, c.phone, c.email, c.status, c.notes, c.created_at, c.approved_at, c.last_login, "
                    "c.expires_at, c.plan_months, r.name AS ref_name, r.code AS ref_code "
                    "FROM clients c LEFT JOIN referrers r ON r.id=c.referrer_id WHERE c.email != 'vista-previa@servia.local' ORDER BY CASE c.status WHEN 'pendiente' THEN 0 WHEN 'aprobado' THEN 1 ELSE 2 END, c.id DESC")
    for r in rows:
        r["status"] = effective_status(r)
    return J({"items": rows, "default_months": int(db.get_setting("client_default_months", 2) or 2)})


async def admin_item(request):
    u = _admin(request)
    if not u:
        return J({"error": "sem permissão"}, 403)
    cid = int(request.path_params["id"])
    c = db.one("SELECT * FROM clients WHERE id=?", (cid,))
    if not c:
        return J({"error": "não encontrado"}, 404)
    if request.method == "DELETE":
        db.execute("DELETE FROM client_sessions WHERE client_id=?", (cid,))
        db.delete("clients", cid)
        db.log("info", "clientes", f"Cliente {c['email']} excluído por {u['username']}")
        return J({"ok": True})
    b = await body(request)
    upd = {}
    if b.get("status") in STATUS:
        upd["status"] = b["status"]
        if b["status"] == "aprobado":
            # aprovar por N meses (1 a 12). Renovar: soma a partir do vencimento atual, se ainda não venceu
            months = max(1, min(12, int(b.get("months") or db.get_setting("client_default_months", 2) or 2)))
            now = datetime.now(timezone.utc)
            base = now
            if b.get("renew") and c.get("expires_at") and c["status"] == "aprobado":
                cur = datetime.fromisoformat(c["expires_at"])
                base = cur if cur > now else now
            upd["expires_at"] = add_months(base, months).isoformat()
            upd["plan_months"] = months
            if c["status"] != "aprobado" or not c.get("approved_at"):
                upd["approved_at"] = db.now_iso()
            if c.get("referrer_id") and not c.get("ref_counted"):
                # 1ª aprovação de um cliente indicado: +1 ponto para o indicador (renovação não conta de novo)
                upd["ref_counted"] = 1
                db.execute("UPDATE referrers SET points=COALESCE(points,0)+1, total=COALESCE(total,0)+1 WHERE id=?",
                           (c["referrer_id"],))
        if b["status"] in ("bloqueado", "rechazado"):
            db.execute("DELETE FROM client_sessions WHERE client_id=?", (cid,))
    if "notes" in b:
        upd["notes"] = (b.get("notes") or "")[:500]
    if upd:
        db.update("clients", cid, upd)
        db.log("info", "clientes", f"Cliente {c['email']}: {upd} por {u['username']}")
    return J({"ok": True})


async def admin_reports(request):
    """Anúncios com avisos de 'já alugado' (e os que saíram sozinhos), para o administrador decidir."""
    if not _admin(request):
        return J({"error": "sem permissão"}, 403)
    from .home import city_label
    rows = db.query("SELECT o.id, o.category_slug, o.location_name, o.price, o.phone, o.status, SUBSTR(o.text,1,300) AS text, "
                    "COUNT(r.id) AS reports, MAX(r.at) AS last_at FROM opportunities o JOIN rental_reports r ON r.opportunity_id=o.id "
                    "GROUP BY o.id, o.category_slug, o.location_name, o.price, o.phone, o.status, o.text ORDER BY reports DESC, last_at DESC")
    for r in rows:
        r["ref"] = ref_of(r["id"])
        r["ciudad"] = city_label(r["location_name"])
    return J({"items": rows, "threshold": int(db.get_setting("home_rented_threshold", 5) or 5)})


async def admin_opp_status(request):
    """Arquivar / confirmar alugado / devolver ao site."""
    u = _admin(request)
    if not u:
        return J({"error": "sem permissão"}, 403)
    oid = int(request.path_params["id"])
    b = await body(request)
    st = b.get("status")
    if st not in ("arquivada", "alugada", "nova"):
        return J({"error": "status inválido"}, 400)
    db.update("opportunities", oid, {"status": st, "updated_at": db.now_iso()})
    if st == "nova" and b.get("clear_reports"):
        db.execute("DELETE FROM rental_reports WHERE opportunity_id=?", (oid,))
    db.log("info", "home", f"Anúncio Ref. {ref_of(oid)} → {st} por {u['username']}")
    return J({"ok": True})



# ---------------------------------------------------------------- convites (indicadores)
def norm_code(v):
    """Código do indicador: só letras, números, _ e -; maiúscula/minúscula tanto faz."""
    return re.sub(r"[^A-Za-z0-9_-]", "", str(v or ""))[:40]


async def invite(request):
    """serviahome.com/invite/CODIGO → guarda o código por 60 dias e abre o cadastro já preenchido."""
    code = norm_code(request.path_params["code"])
    ok = code and db.one("SELECT id, code FROM referrers WHERE UPPER(code)=? AND active=1", (code.upper(),))
    r = RedirectResponse("/?registro=1", 303)
    if ok:
        r.set_cookie(REF_COOKIE, ok["code"], max_age=REF_DAYS * 86400, samesite="lax")
    return r


def _ref_row(r):
    r["cadastros"] = db.scalar("SELECT COUNT(*) AS n FROM clients WHERE referrer_id=?", (r["id"],))
    r["link"] = f"https://serviahome.com/invite/{r['code']}"
    return r


async def admin_referrers(request):
    u = _admin(request)
    if not u:
        return J({"error": "sem permissão"}, 403)
    if request.method == "POST":
        b = await body(request)
        name = " ".join((b.get("name") or "").split())[:120]
        email = (b.get("email") or "").strip().lower()[:160]
        code = norm_code(b.get("code"))
        if len(name) < 2:
            return J({"error": "Escreva o nome do indicador."}, 400)
        if email and not EMAIL_RE.match(email):
            return J({"error": "E-mail inválido."}, 400)
        if len(code) < 3:
            return J({"error": "O código precisa ter pelo menos 3 letras/números."}, 400)
        if db.one("SELECT id FROM referrers WHERE UPPER(code)=?", (code.upper(),)):
            return J({"error": f"O código {code} já existe. Escolha outro."}, 409)
        rid = db.insert("referrers", {"name": name, "email": email, "code": code, "active": 1,
                                      "points": 0, "total": 0, "created_at": db.now_iso()})
        db.log("info", "convites", f"Indicador {name} ({code}) criado por {u['username']}")
        return J({"ok": True, "id": rid})
    rows = [_ref_row(r) for r in db.query("SELECT * FROM referrers ORDER BY active DESC, name")]
    return J({"items": rows})


async def admin_referrer(request):
    u = _admin(request)
    if not u:
        return J({"error": "sem permissão"}, 403)
    rid = int(request.path_params["id"])
    r = db.one("SELECT * FROM referrers WHERE id=?", (rid,))
    if not r:
        return J({"error": "não encontrado"}, 404)
    if request.method == "GET":   # lista de indicados (para print de transparência)
        rows = db.query("SELECT email, name, status, created_at, approved_at, ref_counted FROM clients "
                        "WHERE referrer_id=? ORDER BY id", (rid,))
        return J({"referrer": _ref_row(r), "items": rows})
    b = await body(request)
    act = b.get("action")
    if act == "zerar":
        db.execute("UPDATE referrers SET points=0, last_reset_at=? WHERE id=?", (db.now_iso(), rid))
    elif act == "arquivar":
        db.execute("UPDATE referrers SET active=0 WHERE id=?", (rid,))
    elif act == "reativar":
        db.execute("UPDATE referrers SET active=1 WHERE id=?", (rid,))
    elif act == "excluir":
        # os clientes continuam; só perdem o "indicado por"
        db.execute("UPDATE clients SET referrer_id=NULL WHERE referrer_id=?", (rid,))
        db.execute("DELETE FROM referrers WHERE id=?", (rid,))
    else:
        return J({"error": "ação inválida"}, 400)
    db.log("info", "convites", f"Indicador {r['name']} ({r['code']}): {act} por {u['username']} (pontos antes: {r['points']})")
    return J({"ok": True})


routes = [
    Route("/api/c/anuncios/{id:int}/alquilado", report_rented, methods=["POST"]),
    Route("/api/home/reports", admin_reports),
    Route("/api/home/opp/{id:int}/status", admin_opp_status, methods=["POST"]),
    Route("/api/c/register", register, methods=["POST"]),
    Route("/invite/{code}", invite),
    Route("/api/convites", admin_referrers, methods=["GET", "POST"]),
    Route("/api/convites/{id:int}", admin_referrer, methods=["GET", "POST"]),
    Route("/api/c/login", login, methods=["POST"]),
    Route("/api/c/logout", logout, methods=["POST"]),
    Route("/api/c/me", me),
    Route("/api/c/ciudades", cities),
    Route("/api/c/planes", plans),
    Route("/api/c/opiniones", opinions),
    Route("/api/c/anuncios", listings),
    Route("/api/clients", admin_list),
    Route("/admin/ver-como-cliente", admin_preview),
    Route("/api/clients/{id:int}", admin_item, methods=["PATCH", "DELETE"]),
]
