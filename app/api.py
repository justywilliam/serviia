"""API HTTP do SERVIIA (painel e extensão)."""
import csv
import io
import json
import re
from datetime import timedelta
from urllib.parse import urlparse

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from . import auth, automation, config, db
from .connectors import REGISTRY
from .dates import freshness, start_of_day_utc
from .engine import ENGINE, delete_opportunity, discover_sources, ingest, run_modules, run_source
from .pipeline import DISCARD_REASONS, has_direct_link

COOKIE = "sv_session"


def J(data, status=200):
    return JSONResponse(data, status_code=status)


def need_user(fn):
    async def wrapper(request: Request):
        u = auth.user_from_session(request.cookies.get(COOKIE))
        if not u:
            return J({"error": "não autenticado"}, 401)
        request.state.user = u
        return await fn(request)
    return wrapper


def need_admin(fn):
    @need_user
    async def wrapper(request: Request):
        if request.state.user["role"] != "admin":
            return J({"error": "sem permissão"}, 403)
        return await fn(request)
    return wrapper


def need_key(fn):
    async def wrapper(request: Request):
        k = auth.check_api_key(request.headers.get("x-api-key"), request.headers.get("user-agent", "")[:200])
        if not k:
            return J({"error": "chave de API inválida"}, 401)
        request.state.key = k
        return await fn(request)
    return wrapper


async def body(request):
    try:
        return await request.json()
    except Exception:
        return {}


def pid(request, name="id"):
    return int(request.path_params[name])


# ---------------------------------------------------------------- auth
async def login(request):
    from . import security
    b = await body(request)
    ip = security.client_ip(request)
    mins = security.locked(ip, b.get("username", ""))
    if mins:
        return J({"error": f"Muitas senhas erradas. Tente de novo em {mins} minuto(s)."}, 429)
    tok = auth.login(b.get("username", ""), b.get("password", ""))
    if not tok:
        security.failed(ip, b.get("username", ""), request)
        return J({"error": "usuário ou senha inválidos"}, 401)
    security.succeeded(ip, b.get("username", ""))
    r = J({"ok": True})
    r.set_cookie(COOKIE, tok, httponly=True, samesite="lax", max_age=14 * 86400)
    return r


async def setup_status(request):
    return J({"needs_setup": auth.needs_setup()})


async def setup(request):
    """Primeiro acesso: cria o administrador. Só funciona enquanto não existe nenhum usuário."""
    if not auth.needs_setup():
        return J({"error": "já configurado"}, 403)
    b = await body(request)
    if not b.get("username") or len(b.get("password", "")) < 8:
        return J({"error": "usuário e senha (mínimo 8 caracteres) obrigatórios"}, 400)
    db.insert("users", {"username": b["username"], "password_hash": auth.hash_password(b["password"]),
                        "role": "admin", "active": 1, "created_at": db.now_iso()})
    db.log("info", "auth", f"Administrador criado no primeiro acesso: {b['username']}")
    tok = auth.login(b["username"], b["password"])
    r = J({"ok": True})
    r.set_cookie(COOKIE, tok, httponly=True, samesite="lax", max_age=14 * 86400)
    return r


async def logout(request):
    auth.logout(request.cookies.get(COOKIE, ""))
    r = J({"ok": True})
    r.delete_cookie(COOKIE)
    return r


@need_user
async def me(request):
    return J(request.state.user)


# ---------------------------------------------------------------- painel
@need_user
async def stats(request):
    mod = request.query_params.get("module") or ("home" if config.IS_HOME else "servicos")
    today = start_of_day_utc(0).isoformat()
    q = db.scalar
    grp = lambda col: db.query(f"SELECT COALESCE({col},'(sem)') AS k, COUNT(*) AS n FROM opportunities "
                               f"WHERE COALESCE(module,'servicos')=? GROUP BY COALESCE({col},'(sem)') ORDER BY n DESC LIMIT 15", (mod,))
    fr = {"hoje": 0, "ontem": 0, "2_dias": 0, "antiga": 0, "desconhecida": 0}
    for r in db.query("SELECT published_at, date_certainty FROM opportunities WHERE COALESCE(module,'servicos')=?", (mod,)):
        fr[freshness(r["published_at"], r["date_certainty"])] += 1
    return J({
        "total": q("SELECT COUNT(*) AS n FROM opportunities WHERE COALESCE(module,'servicos')=?", (mod,)),
        "today": q("SELECT COUNT(*) AS n FROM opportunities WHERE discovered_at>=? AND COALESCE(module,'servicos')=?", (today, mod)),
        "unseen": q("SELECT COUNT(*) AS n FROM opportunities WHERE seen=0 AND COALESCE(module,'servicos')=?", (mod,)),
        "pending_tasks": len(db.get_setting("ext_pending") or []),
        "by_category": grp("category_slug"), "by_location": grp("location_name"), "by_platform": grp("platform"),
        "by_freshness": fr,
        "dup_discarded": q("SELECT COUNT(*) AS n FROM discards WHERE reason='duplicada'"),
        "old_discarded": q("SELECT COUNT(*) AS n FROM discards WHERE reason='antiga'"),
        "discards_by_reason": db.query("SELECT reason AS k, COUNT(*) AS n FROM discards GROUP BY reason ORDER BY n DESC"),
        "sources_ok": q("SELECT COUNT(*) AS n FROM sources WHERE active=1 AND status='funcionando'"),
        "sources_failed": q("SELECT COUNT(*) AS n FROM sources WHERE active=1 AND status='com_falha'"),
        "sources_active": q("SELECT COUNT(*) AS n FROM sources WHERE active=1"),
        "recent_runs": db.query("SELECT r.*, s.name AS source_name FROM search_runs r LEFT JOIN sources s "
                                "ON s.id=r.source_id ORDER BY r.id DESC LIMIT 15"),
        "engine": ENGINE.status(),
        "pending_actions": q("SELECT COUNT(*) AS n FROM automation_actions WHERE status IN ('pendente','aguardando_confirmacao')"),
    })


@need_user
async def home_summary(request):
    """Contagens para o painel Home: por setor, cidade e tipo de aluguel (respeitando o período escolhido)."""
    from .home import CATEGORIES, cities_for_panel
    p = dict(request.query_params)
    p["module"] = "home"
    base = {k: v for k, v in p.items() if k in ("module", "freshness")}
    where, args = _opp_filters(base)
    rows = db.query(f"SELECT category_slug, location_name, COALESCE(rental_term,'longa') AS term, phone, seen, discovered_at "
                    f"FROM opportunities WHERE {where}", args)
    today = start_of_day_utc(0).isoformat()
    cat = {slug: 0 for slug, _ in CATEGORIES}
    city = {c["name"]: 0 for c in cities_for_panel()}
    term = {"longa": 0, "temporada": 0}
    for r in rows:
        cat[r["category_slug"]] = cat.get(r["category_slug"], 0) + 1
        if r["location_name"] in city:
            city[r["location_name"]] += 1
        term[r["term"]] = term.get(r["term"], 0) + 1
    return J({"total": len(rows), "today": sum(1 for r in rows if r["discovered_at"] >= today),
              "unseen": sum(1 for r in rows if not r["seen"]), "with_phone": sum(1 for r in rows if r["phone"]),
              "categories": [{"slug": s_, "name": n, "n": cat.get(s_, 0)} for s_, n in CATEGORIES],
              "cities": city, "city_list": [dict(c, n=city[c["name"]]) for c in cities_for_panel()], "terms": term})


@need_user
async def home_run_now(request):
    """SERVIA Home: faz UMA rodada agora (fora dos horários). No fim, volta a esperar o próximo horário."""
    ENGINE.start_round(f"manual por {request.state.user['username']}")
    return J(ENGINE.status())


@need_user
async def home_media_test(request):
    """Diagnóstico: o servidor consegue baixar esta imagem?"""
    import requests as rq
    from .media import UA
    b = await body(request)
    u = b.get("url") or ""
    out = {}
    for ref in (True, False):
        try:
            h = {"User-Agent": UA, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"}
            if ref:
                h["Referer"] = "https://www.idealista.com/"
            r = rq.get(u, headers=h, timeout=12)
            out["ref" if ref else "noref"] = [r.status_code, r.headers.get("content-type"), len(r.content)]
        except Exception as e:
            out["ref" if ref else "noref"] = str(e)[:120]
    return J(out)


@need_user
async def change_password(request):
    """O próprio administrador troca a senha: pede a atual, a nova duas vezes, e exige senha forte."""
    from . import security
    b = await body(request)
    u = db.one("SELECT * FROM users WHERE id=?", (request.state.user["id"],))
    if not u or not auth.check_password(b.get("current", ""), u["password_hash"]):
        security.failed(security.client_ip(request), u["username"] if u else "", request)
        return J({"error": "A senha atual está errada."}, 400)
    new = b.get("new", "")
    if new != b.get("confirm", ""):
        return J({"error": "A nova senha e a confirmação não são iguais."}, 400)
    if not security.strong(new):
        return J({"error": "Senha fraca: use no mínimo 10 caracteres, com letras, números e um símbolo (ex.: ! @ # $)."}, 400)
    db.update("users", u["id"], {"password_hash": auth.hash_password(new)})
    # derruba as outras sessões abertas (outros navegadores precisam entrar de novo com a senha nova)
    cur = auth._h(request.cookies.get(COOKIE) or "")
    db.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (u["id"], cur))
    db.log("info", "seguranca", f"Senha do usuário {u['username']} trocada")
    return J({"ok": True})


@need_user
async def security_email_key(request):
    """O administrador cola a chave do Resend (envio de e-mails). Ela nunca volta para a tela."""
    from . import security
    b = await body(request)
    key = (b.get("key") or "").strip()
    if key and not key.startswith("re_"):
        return J({"error": "A chave do Resend começa com re_"}, 400)
    db.set_setting("resend_api_key", key)
    if key and b.get("test"):
        ok = security.send_alert("✅ SERVIA Home: teste de alerta por e-mail",
                                 "Se você recebeu este e-mail, os alertas de segurança do painel estão funcionando.")
        return J({"ok": ok, "tested": True})
    return J({"ok": True})


@need_user
async def security_info(request):
    from . import security
    st = db.get_setting("login_fails") or {}
    now = db.now_iso()
    return J({"alert_emails": db.get_setting("alert_emails") or [], "email_ok": bool(db.get_setting("resend_api_key")),
              "max_tries": security.MAX_IP, "lock_min": security.LOCK_MIN,
              "locked": [{"who": k, "until": v["until"]} for k, v in st.items() if (v.get("until") or "") > now]})


@need_user
async def home_backups(request):
    from . import backup
    return J({"items": backup.list_backups(), "last": db.get_setting("backup_last"), "drive_url": db.get_setting("backup_drive_url") or "",
              "drive_last": db.get_setting("backup_drive_last"), "auto": bool(db.get_setting("backup_auto", True)),
              "time": db.get_setting("backup_time") or "06:00", "script": backup.apps_script(),
              "running": bool(db.get_setting("backup_running")),
              "check_enabled": bool(db.get_setting("home_check_enabled", False)), "check_time": db.get_setting("home_check_time") or "07:00"})


@need_user
async def home_backup_now(request):
    """Faz o backup completo agora (em segundo plano) e, se pedido, manda para o Drive."""
    import threading
    from . import backup
    b = await body(request)
    if db.get_setting("backup_running"):
        return J({"ok": False, "error": "já tem um backup em andamento"})

    def work():
        db.set_setting("backup_running", True)
        try:
            backup.run("manual", drive=bool(b.get("drive", True)))
        except Exception as e:
            db.log("error", "backup", "Erro no backup", repr(e))
        finally:
            db.set_setting("backup_running", False)
    threading.Thread(target=work, daemon=True).start()
    return J({"ok": True})


@need_user
async def home_backup_config(request):
    b = await body(request)
    if "drive_url" in b:
        u = (b.get("drive_url") or "").strip()
        if u and not u.startswith("https://script.google.com/"):
            return J({"error": "o link tem que começar com https://script.google.com/"}, 400)
        db.set_setting("backup_drive_url", u)
    if "auto" in b:
        db.set_setting("backup_auto", bool(b["auto"]))
    return J({"ok": True})


@need_user
async def home_backup_file(request):
    from starlette.responses import FileResponse
    from . import backup
    name = request.path_params["name"]
    if not re.fullmatch(r"backup-completo-[\d_-]+\.zip", name):
        return J({"error": "arquivo inválido"}, 400)
    f = backup.OUT / name
    if not f.exists():
        return J({"error": "não encontrado"}, 404)
    return FileResponse(f, filename=name, media_type="application/zip")


@need_user
async def home_captcha_clear(request):
    """Tira o aviso de captcha do painel (todos os sites ou só um)."""
    b = await body(request) if request.method == "POST" else {}
    sites = db.get_setting("captcha_sites") or {}
    if b.get("site"):
        sites.pop(b["site"], None)
    else:
        sites = {}
    db.set_setting("captcha_sites", sites)
    return J({"ok": True})


@need_user
async def home_review_now(request):
    """Coloca a revisão de fotos dos anúncios já salvos no começo da fila da rodada atual."""
    rv = review_tasks()
    pend = [t for t in (db.get_setting("ext_pending") or []) if not str(t.get("key", "")).startswith("r:")]
    for t in rv:
        t["known_stop"] = 0
    db.set_setting("ext_pending", rv + pend)
    return J({"review_tasks": len(rv), "pending": len(rv) + len(pend)})


@need_user
async def home_add_platforms(request):
    """Acrescenta à fila da rodada atual as páginas de portais novos (ex.: Fotocasa, Habitaclia), intercaladas no fim."""
    b = await body(request)
    from .home import portal_pages
    plats = b.get("platforms") or []
    pend = db.get_setting("ext_pending") or []
    keys = {t.get("key") for t in pend}
    new = []
    for pg in portal_pages(plats):
        key = f"p:{pg['url']}"
        if key in keys:
            continue
        new.append({"type": "page", "key": key, "module": "home", "url": pg["url"], "name": pg["url"],
                    "scroll_rounds": int(db.get_setting("home_page_scroll_rounds", 10)), "city": pg.get("city"),
                    "strict": bool(pg.get("strict")), "cities": pg.get("cities"), "max_details": pg.get("max_details", 0),
                    "known_stop": int(db.get_setting("home_known_stop", 10))})
    db.set_setting("ext_pending", pend + new)
    return J({"added": len(new), "pending": len(pend) + len(new)})


async def mode(request):
    return J({"mode": config.APP_MODE})


@need_user
async def home_only(request):
    """Teste: o robô percorre só o Home (aluguéis), já, sem esperar. on=false volta ao normal."""
    b = await body(request)
    on = bool(b.get("on", True))
    db.set_setting("run_modules", ["home"] if on else ["servicos", "home"])
    db.set_setting("ext_pending", [])
    if on:  # releitura completa da semana nos grupos de aluguel
        db.execute("UPDATE fb_groups SET deep_reads=0 WHERE module='home'")
    ENGINE.start()
    db.log("info", "motor", "Modo só aluguéis (Home) ligado" if on else "Modo completo (Serviços + Home) ligado")
    return J({"run_modules": db.get_setting("run_modules"), "state": "rodando"})


@need_user
async def home_clear_nophone(request):
    """Home: apaga os anúncios que vieram SEM telefone (podem ser achados de novo, agora com o número)."""
    ids = [r["id"] for r in db.query("SELECT id FROM opportunities WHERE module='home' AND (phone IS NULL OR phone='')")]
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        q = ",".join("?" * len(part))
        for t in ("opportunity_sources", "opportunity_history"):
            db.execute(f"DELETE FROM {t} WHERE opportunity_id IN ({q})", part)
        db.execute(f"DELETE FROM opportunities WHERE id IN ({q})", part)
    db.log("info", "home", f"{len(ids)} anúncios sem telefone apagados por {request.state.user['username']}")
    return J({"deleted": len(ids)})


@need_user
async def engine_ctl(request):
    act = request.path_params["action"]
    b = await body(request)
    if act == "start":
        ENGINE.start()
    elif act == "pause":
        ENGINE.pause()
    elif act == "stop":
        ENGINE.stop()
    elif act == "restart":
        ENGINE.restart(reset_initial=bool(b.get("reset_initial")))
    elif act == "status":
        pass
    else:
        return J({"error": "ação inválida"}, 400)
    return J(ENGINE.status())


# ---------------------------------------------------------------- oportunidades
def _opp_filters(p):
    where, args = ["COALESCE(module,'servicos')=?"], [p.get("module") or "servicos"]
    if p.get("price_max"):
        where.append("price IS NOT NULL AND price<=?")
        args.append(int(p["price_max"]))
    if p.get("price_min"):
        where.append("price>=?")
        args.append(int(p["price_min"]))
    if p.get("only_phone") == "1":
        where.append("phone IS NOT NULL")
    if p.get("city"):
        where.append("location_name=?")
        args.append(p["city"])
    if p.get("module") == "home":
        if p.get("ref"):
            import re as _re
            where.append("id=?")
            args.append(int(_re.sub(r"\D", "", p["ref"]) or 0) - 11000)
        elif p.get("archived") == "1":
            where.append("status IN ('arquivada','alugada','alugada_auto','revisao')")
        elif not p.get("status"):
            where.append("COALESCE(status,'nova') NOT IN ('arquivada','alugada','alugada_auto','revisao')")
        if p.get("third_party") in ("0", "1"):
            where.append("COALESCE(third_party,0)=?")
            args.append(int(p["third_party"]))
    if p.get("term"):
        where.append("COALESCE(rental_term,'longa')=?")
        args.append(p["term"])
    for col, key in (("category_slug", "category"), ("location_name", "location"), ("platform", "platform"),
                     ("status", "status"), ("intent", "intent")):
        if p.get(key):
            where.append(f"{col}=?")
            args.append(p[key])
    if p.get("min_score"):
        where.append("score>=?")
        args.append(int(p["min_score"]))
    if p.get("q"):
        where.append("(LOWER(text) LIKE ? OR LOWER(title) LIKE ? OR LOWER(author_name) LIKE ?)")
        args += [f"%{p['q'].lower()}%"] * 3
    if p.get("date_from"):
        where.append("discovered_at>=?")
        args.append(p["date_from"])
    if p.get("unseen") == "1":
        where.append("seen=0")
    fr = p.get("freshness")
    if fr == "desconhecida":
        where.append("(date_certainty='desconhecida' OR published_at IS NULL)")
    elif fr in ("hoje", "ontem", "2_dias"):
        d = {"hoje": 0, "ontem": 1, "2_dias": 2}[fr]
        where.append("published_at>=? AND published_at<? AND date_certainty<>'desconhecida'")
        args += [start_of_day_utc(d).isoformat(), (start_of_day_utc(d) + timedelta(days=1)).isoformat()]
    elif fr == "semana":
        where.append("(published_at>=? OR (published_at IS NULL AND discovered_at>=?))")
        args += [start_of_day_utc(6).isoformat(), start_of_day_utc(6).isoformat()]
    elif fr == "recentes":
        where.append("published_at>=? AND date_certainty<>'desconhecida'")
        args.append(start_of_day_utc(2).isoformat())
    return " AND ".join(where), args


ORDERS = {"recentes": "COALESCE(published_at, discovered_at) DESC", "descoberta": "discovered_at DESC",
          "preco_asc": "price IS NULL, price ASC", "preco_desc": "price IS NULL, price DESC",
          "score": "score DESC, discovered_at DESC"}


@need_user
async def opportunities(request):
    p = dict(request.query_params)
    where, args = _opp_filters(p)
    size = int(p.get("size") or db.get_setting("ui_page_size", 30))
    page = max(1, int(p.get("page") or 1))
    order = ORDERS.get(p.get("order"), ORDERS["recentes"])
    total = db.scalar(f"SELECT COUNT(*) AS n FROM opportunities WHERE {where}", args)
    rows = db.query(f"SELECT id, id + 11000 AS ref, category_slug, subcategory_slug, service_label, intent, intent_conf, urgency, title, "
                    f"SUBSTR(text,1,1200) AS text, author_name, author_url, phone, platform, url, location_name, published_at, price, rooms, rental_term, source_label, images, third_party, "
                    f"date_certainty, discovered_at, score, status, seen, duplicates_count, language "
                    f"FROM opportunities WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                    args + [size, (page - 1) * size])
    for r in rows:
        r["freshness"] = freshness(r["published_at"], r["date_certainty"])
        r["images"] = db.jload(r.get("images"), []) or []
    return J({"total": total, "page": page, "size": size, "items": rows})


@need_user
async def opportunities_csv(request):
    where, args = _opp_filters(dict(request.query_params))
    rows = db.query(f"SELECT * FROM opportunities WHERE {where} ORDER BY discovered_at DESC", args)
    buf = io.StringIO()
    cols = ["id", "service_label", "category_slug", "intent", "location_name", "platform", "url", "author_name",
            "phone", "published_at", "date_certainty", "discovered_at", "score", "status", "text"]
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([r.get(c) for c in cols])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=oportunidades.csv"})


@need_user
async def opportunity(request):
    oid = pid(request)
    if request.method == "DELETE":
        delete_opportunity(oid)
        db.log("info", "painel", f"Oportunidade #{oid} excluída por {request.state.user['username']}")
        return J({"ok": True})
    if request.method == "PATCH":
        b = await body(request)
        upd = {k: b[k] for k in ("status", "category_slug", "subcategory_slug", "location_name") if k in b}
        if upd:
            upd["updated_at"] = db.now_iso()
            db.update("opportunities", oid, upd)
            db.insert("opportunity_history", {"opportunity_id": oid, "at": db.now_iso(), "event": "editada",
                                              "detail": f"{request.state.user['username']}: {json.dumps(upd, ensure_ascii=False)}"})
        return J({"ok": True})
    o = db.one("SELECT * FROM opportunities WHERE id=?", (oid,))
    if not o:
        return J({"error": "não encontrada"}, 404)
    if not o["seen"]:
        db.update("opportunities", oid, {"seen": 1})
    o["score_detail"] = db.jload(o["score_detail"], {})
    o["freshness"] = freshness(o["published_at"], o["date_certainty"])
    o["sources"] = db.query("SELECT * FROM opportunity_sources WHERE opportunity_id=? ORDER BY id", (oid,))
    o["history"] = db.query("SELECT * FROM opportunity_history WHERE opportunity_id=? ORDER BY id", (oid,))
    o.pop("text_norm", None)
    return J(o)


@need_user
async def reclassify(request):
    """Reaplica a classificação atual às oportunidades já gravadas; o que não é cliente vai para Descartes."""
    def run():
        from .classifier import classify
        acc = db.get_setting("accepted_intents", ["procura_profissional", "pedido_orcamento"])
        per = db.get_setting("category_intents", {}) or {}
        moved = 0
        for o in db.query("SELECT * FROM opportunities WHERE COALESCE(module,'servicos')='servicos'"):
            c = classify(o["title"], o["text"])
            ok = c["category_slug"] and c["intent"] in (per.get(c["category_slug"]) or acc)
            reason = None
            if not ok:
                reason = c["intent"] if c["category_slug"] else "fora_das_categorias"
            elif not db.get_setting("accept_unknown_dates", False) and (o["date_certainty"] == "desconhecida" or not o["published_at"]):
                reason = "data_desconhecida"
            elif o["published_at"] and o["published_at"] < start_of_day_utc(int(db.get_setting("initial_days", 3)) - 1).isoformat():
                reason = "antiga"
            elif not has_direct_link({"url": o["url"]}):
                reason = "sem_link_direto"
            if reason:
                db.insert("discards", {"source_id": o["source_id"], "platform": o["platform"], "url": o["url"],
                                       "title": o["title"], "excerpt": (o["text"] or "")[:600],
                                       "reason": reason, "detail": "reclassificação", "at": db.now_iso()})
                delete_opportunity(o["id"])
                moved += 1
            elif c["category_slug"] != o["category_slug"] or c["intent"] != o["intent"]:
                db.update("opportunities", o["id"], {"category_slug": c["category_slug"], "intent": c["intent"],
                                                     "subcategory_slug": c["subcategory_slug"], "updated_at": db.now_iso()})
        # Home: o que não for aluguel sai (volta a ser lido e vai para o módulo certo)
        from .home import classify_home
        _, locs = __import__("app.classifier", fromlist=["x"])._load_taxonomy()
        for o in db.query("SELECT * FROM opportunities WHERE module='home'"):
            h = classify_home(o["title"], o["text"], locs)
            if h["intent"] != "aluga" or not h["category_slug"]:
                delete_opportunity(o["id"])
                moved += 1
        # descartes "por classificação" dos últimos dias saem da lista de já-vistos: na próxima leitura
        # o robô reavalia esses posts com as regras novas (os que forem bons entram)
        cut = start_of_day_utc(int(db.get_setting("initial_days", 3)) - 1).isoformat()
        freed = db.execute("DELETE FROM discards WHERE at>=? AND reason IN ('oferece_servico','empresa_anuncia','publicidade',"
                           "'conversa','indefinido','baixa_confianca','fora_das_categorias','contratacao_realizada',"
                           "'procura_casa','venda','temporada','por_noite','fora_da_area','sem_link_direto')", (cut,))
        db.log("info", "painel", f"Reclassificação: {moved} movidas para descartes; {freed} descartes liberados para reavaliação")
        return moved
    return J({"moved": await run_in_threadpool(run)})


@need_user
async def feedback(request):
    """👎 Não é oportunidade  /  👍 Boa — o robô aprende com isso."""
    oid = pid(request)
    b = await body(request)
    o = db.one("SELECT * FROM opportunities WHERE id=?", (oid,))
    if not o:
        return J({"error": "não encontrada"}, 404)
    label = "bom" if b.get("label") == "bom" else "ruim"
    db.insert("feedback", {"label": label, "category_slug": o["category_slug"], "title": o["title"],
                           "text": f"{o['title'] or ''} {o['text'] or ''}".strip(), "url": o["url"], "at": db.now_iso()})
    if label == "ruim":
        db.insert("discards", {"source_id": o["source_id"], "platform": o["platform"], "url": o["url"], "title": o["title"],
                               "excerpt": (o["text"] or "")[:600], "reason": "marcado_pelo_usuario",
                               "detail": request.state.user["username"], "at": db.now_iso()})
        delete_opportunity(oid)
    else:
        db.update("opportunities", oid, {"status": "vista", "seen": 1})
    db.log("info", "aprendizado", f"Oportunidade #{oid} marcada como {label}")
    return J({"ok": True})


@need_user
async def mark_all_seen(request):
    db.execute("UPDATE opportunities SET seen=1 WHERE seen=0")
    return J({"ok": True})


# ---------------------------------------------------------------- CRUD genérico
CRUD = {
    "sources": ["name", "connector", "url", "config", "status", "active", "interval_minutes", "content_type",
                "categories", "access", "method", "auth_required", "api_required", "est_cost", "restrictions",
                "features", "notes", "module"],
    "categories": ["slug", "name", "parent_slug", "keywords", "phrases", "negative", "priority", "active"],
    "locations": ["name", "kind", "parent", "aliases", "country", "province", "priority", "active"],
    "source_candidates": ["status", "notes"],
    "fb_groups": ["name", "url", "group_id", "membership", "category_slug", "region", "active", "notes", "module"],
    "automation_templates": ["kind", "name", "text", "category_slug", "language", "active"],
    "automation_tasks": ["name", "kind", "template_id", "group_ids", "schedule", "mode", "active"],
}
JSON_FIELDS = {"config", "keywords", "phrases", "negative", "aliases", "group_ids", "schedule"}
ORDER = {"sources": "active DESC, name", "categories": "COALESCE(parent_slug, slug), parent_slug IS NOT NULL, name",
         "locations": "kind, name", "source_candidates": "id DESC", "fb_groups": "name",
         "automation_templates": "name", "automation_tasks": "name"}


def _decode(table, row):
    for f in JSON_FIELDS:
        if f in row:
            row[f] = db.jload(row[f], row[f])
    return row


@need_user
async def crud_list(request):
    t = request.path_params["table"]
    if t not in CRUD:
        return J({"error": "tabela inválida"}, 404)
    if request.method == "POST":
        b = await body(request)
        data = {k: b[k] for k in CRUD[t] if k in b}
        if t in ("sources", "fb_groups", "automation_templates", "automation_tasks"):
            data["created_at"] = db.now_iso()
        try:
            new_id = db.insert(t, data)
        except Exception as e:
            return J({"error": str(e)}, 400)
        db.log("info", "painel", f"{t}: criado #{new_id} por {request.state.user['username']}")
        return J({"id": new_id})
    rows = db.query(f"SELECT * FROM {t} ORDER BY {ORDER[t]}")
    return J([_decode(t, r) for r in rows])


@need_user
async def crud_item(request):
    t, i = request.path_params["table"], pid(request)
    if t not in CRUD:
        return J({"error": "tabela inválida"}, 404)
    if request.method == "DELETE":
        db.delete(t, i)
        db.log("info", "painel", f"{t}: removido #{i} por {request.state.user['username']}")
        return J({"ok": True})
    if request.method in ("PATCH", "PUT"):
        b = await body(request)
        db.update(t, i, {k: b[k] for k in CRUD[t] if k in b})
        return J({"ok": True})
    r = db.one(f"SELECT * FROM {t} WHERE id=?", (i,))
    return J(_decode(t, r)) if r else J({"error": "não encontrado"}, 404)


@need_user
async def connectors(request):
    return J([{"key": k, "label": c.label, "push_only": c.push_only} for k, c in REGISTRY.items()])


@need_user
async def source_run(request):
    st = await run_in_threadpool(run_source, pid(request), True)
    if st:
        st.pop("new_ids", None)
    return J(st or {"error": "fonte não encontrada"})


@need_user
async def discovery_run(request):
    n = await run_in_threadpool(discover_sources)
    return J({"added": n})


@need_user
async def candidate_promote(request):
    c = db.one("SELECT * FROM source_candidates WHERE id=?", (pid(request),))
    if not c:
        return J({"error": "não encontrado"}, 404)
    sid = db.insert("sources", {"name": c["domain"], "connector": "html_generic", "url": c["url"],
                                "config": {"urls": [c["url"]], "item": "article", "title": "h2", "text": "p",
                                           "link": "a", "date": "time"},
                                "status": "em_analise", "active": 0, "created_at": db.now_iso(),
                                "notes": f"Descoberta: {c['found_by']}"})
    db.update("source_candidates", c["id"], {"status": "em_analise"})
    return J({"source_id": sid})


# ---------------------------------------------------------------- config, logs, descartes
@need_user
async def settings(request):
    if request.method == "PUT":
        b = await body(request)
        for k, v in b.items():
            db.set_setting(k, v)
        db.log("info", "painel", f"Configurações alteradas por {request.state.user['username']}", list(b.keys()))
    return J(db.all_settings())


@need_user
async def logs(request):
    p = request.query_params
    where, args = ["1=1"], []
    if p.get("level"):
        where.append("level=?")
        args.append(p["level"])
    if p.get("module"):
        where.append("module=?")
        args.append(p["module"])
    return J(db.query(f"SELECT * FROM activity_log WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT 300", args))


@need_user
async def runs(request):
    return J(db.query("SELECT r.*, s.name AS source_name FROM search_runs r LEFT JOIN sources s ON s.id=r.source_id "
                      "ORDER BY r.id DESC LIMIT 300"))


@need_user
async def discards(request):
    p = request.query_params
    if p.get("reason"):
        rows = db.query("SELECT * FROM discards WHERE reason=? ORDER BY id DESC LIMIT 300", (p["reason"],))
    else:
        rows = db.query("SELECT * FROM discards ORDER BY id DESC LIMIT 300")
    return J({"reasons": DISCARD_REASONS, "items": rows})


@need_user
async def discard_restore(request):
    d = db.one("SELECT * FROM discards WHERE id=?", (pid(request),))
    if not d:
        return J({"error": "não encontrado"}, 404)
    from .classifier import classify
    c = classify(d["title"], d["excerpt"])
    oid = db.insert("opportunities", {
        "category_slug": c["category_slug"], "subcategory_slug": c["subcategory_slug"], "intent": c["intent"],
        "intent_conf": c["intent_conf"], "title": d["title"], "text": d["excerpt"], "platform": d["platform"],
        "url": d["url"], "location_name": c["location_name"], "date_certainty": "desconhecida",
        "discovered_at": d["at"], "updated_at": db.now_iso(), "score": 0, "class_method": "restaurada_manual",
        "status": "nova", "seen": 0, "duplicates_count": 0, "source_id": d["source_id"]})
    db.insert("opportunity_history", {"opportunity_id": oid, "at": db.now_iso(), "event": "restaurada",
                                      "detail": f"De descarte #{d['id']} ({d['reason']}) por {request.state.user['username']}"})
    db.delete("discards", d["id"])
    return J({"id": oid})


# ---------------------------------------------------------------- usuários e chaves
@need_admin
async def users(request):
    if request.method == "POST":
        b = await body(request)
        if not b.get("username") or len(b.get("password", "")) < 6:
            return J({"error": "usuário e senha (mín. 6) obrigatórios"}, 400)
        uid = db.insert("users", {"username": b["username"], "password_hash": auth.hash_password(b["password"]),
                                  "role": b.get("role", "operador"), "active": 1, "created_at": db.now_iso()})
        return J({"id": uid})
    return J(db.query("SELECT id, username, role, active, created_at, last_login FROM users ORDER BY id"))


@need_admin
async def user_item(request):
    i = pid(request)
    if request.method == "DELETE":
        if i == request.state.user["id"]:
            return J({"error": "não pode remover a si mesmo"}, 400)
        db.delete("users", i)
        return J({"ok": True})
    b = await body(request)
    upd = {}
    if b.get("password"):
        upd["password_hash"] = auth.hash_password(b["password"])
    for k in ("role", "active"):
        if k in b:
            upd[k] = b[k]
    db.update("users", i, upd)
    return J({"ok": True})


@need_admin
async def api_keys(request):
    if request.method == "POST":
        b = await body(request)
        kid, key = auth.create_api_key(b.get("name") or "Extensão Chrome")
        return J({"id": kid, "key": key})
    return J(db.query("SELECT id, name, prefix, active, created_at, last_used_at, last_info FROM api_keys ORDER BY id DESC"))


@need_admin
async def api_key_item(request):
    db.update("api_keys", pid(request), {"active": 0})
    return J({"ok": True})


# ---------------------------------------------------------------- automação
@need_user
async def task_run(request):
    t = db.one("SELECT * FROM automation_tasks WHERE id=?", (pid(request),))
    if not t:
        return J({"error": "não encontrada"}, 404)
    return J({"created": automation.generate_actions(t, manual=True)})


@need_user
async def actions(request):
    st = request.query_params.get("status")
    q = ("SELECT a.*, g.name AS group_name, g.url AS group_url, g.membership, t.name AS task_name "
         "FROM automation_actions a LEFT JOIN fb_groups g ON g.id=a.group_id "
         "LEFT JOIN automation_tasks t ON t.id=a.task_id")
    rows = db.query(q + " WHERE a.status=? ORDER BY a.id DESC LIMIT 300", (st,)) if st else \
        db.query(q + " ORDER BY a.id DESC LIMIT 300")
    return J(rows)


@need_user
async def action_item(request):
    b = await body(request)
    if b.get("status") not in automation.STATUS:
        return J({"error": "status inválido"}, 400)
    db.update("automation_actions", pid(request), {"status": b["status"], "result": b.get("result"),
                                                   "executed_by": request.state.user["username"],
                                                   "updated_at": db.now_iso()})
    return J({"ok": True})


# ---------------------------------------------------------------- extensão (chave de API)
def _ext_source(platform, module="servicos"):
    s = db.one("SELECT * FROM sources WHERE connector='extension' AND config LIKE ? AND COALESCE(module,'servicos')=? "
               "ORDER BY id LIMIT 1", (f'%"{platform}"%', module))
    if not s:
        sid = db.insert("sources", {"name": f"{platform} (extensão{' — Home' if module == 'home' else ''})",
                                    "connector": "extension", "config": {"platform": platform}, "module": module,
                                    "status": "funcionando", "active": 1, "created_at": db.now_iso()})
        s = db.one("SELECT * FROM sources WHERE id=?", (sid,))
    return s


DEFAULT_SELECTORS = {
    "article": "[aria-posinset]",
    "message": '[data-ad-rendering-role="story_message"], [data-ad-preview="message"], [data-ad-comet-preview="message"]',
    "author": '[data-ad-rendering-role="profile_name"] a, h2 a, h3 a, h4 a, strong a',
}


def _ext_tasks(s, pages, groups, fb, advance=False):
    """Lista da próxima rodada: grupos do Facebook (Alicante primeiro) intercalados com buscas de classificados.
    Cada item é enviado ao painel assim que termina."""
    page_tasks = []
    if pages:
        k = min(int(s.get("extension_pages_per_cycle", 10)), len(pages))
        pc = int(s.get("ext_page_cursor") or 0) % len(pages)
        page_tasks = []
        for i in range(k):
            pg = pages[(pc + i) % len(pages)]
            info, mod = (pg if isinstance(pg, (list, tuple)) else (pg, "servicos"))
            info = info if isinstance(info, dict) else {"url": info}
            url = info["url"]
            page_tasks.append({"type": "page", "key": f"p:{url}", "module": mod, "url": url, "name": url, "scroll_rounds": 2,
                               "city": info.get("city"), "strict": bool(info.get("strict")), "cities": info.get("cities"),
                               **({"max_details": info["max_details"]} if "max_details" in info else {})})
        if advance:
            db.set_setting("ext_page_cursor", (pc + k) % len(pages))
    group_tasks = []
    if groups:
        n = min(int(s.get("extension_groups_per_cycle", 8)), len(groups))
        cur = int(s.get("ext_group_cursor") or 0) % len(groups)
        chosen = [groups[(cur + i) % len(groups)] for i in range(n)]
        if advance:
            db.set_setting("ext_group_cursor", (cur + n) % len(groups))
        from datetime import datetime, timedelta, timezone
        from .dates import start_of_day_utc
        deep_visits = int(s.get("extension_deep_visits", 3))
        days = int(s.get("initial_days", 3))
        for g in chosen:
            last = g.get("last_read_at")
            stale = (not last) or datetime.fromisoformat(last) < datetime.now(timezone.utc) - timedelta(hours=26)
            # as primeiras visitas (e quando o grupo ficou parado >1 dia) leem os 3 dias inteiros;
            # depois, relê todos os posts de HOJE a cada visita
            home = g.get("module") == "home"
            # SERVIA Home: só a 1ª leitura (ou grupo parado >26 h) é profunda; depois lê só o que entrou desde a última leitura
            deep = (g.get("deep_reads") or 0) < (1 if home else deep_visits) or stale
            gdays = int(s.get("home_days", 7)) if home else days
            cutoff = start_of_day_utc(gdays - 1 if deep else 0)
            if home and not deep and last:
                cutoff = datetime.fromisoformat(last) - timedelta(hours=1)
            url = g["url"] or ""
            if "facebook.com/groups/" in url:
                url = url.split("?")[0] + "?sorting_setting=CHRONOLOGICAL"
            group_tasks.append({"type": "group", "key": f"g:{g['id']}", "module": g.get("module") or "servicos",
                                "id": g["id"], "name": g["name"], "url": g["url"], "open_url": url,
                                "region": g["region"], "deep": deep, "cutoff_ms": int(cutoff.timestamp() * 1000),
                                "max_rounds": int(s.get("extension_max_rounds_deep", 80) if deep else s.get("extension_max_rounds_today", 40))})
            if home and not deep:
                # tempo por grupo (o leitor converte: 60 voltas = até 10 min; 40 = até 5 min):
                # grupo que trouxe muitos posts na leitura anterior é "grande"
                big = (g.get("last_read_count") or 0) >= int(s.get("home_fb_big_posts", 30))
                group_tasks[-1]["max_rounds"] = 60 if big else 40
    if config.IS_HOME:
        for t in page_tasks:
            t["scroll_rounds"] = int(s.get("home_page_scroll_rounds", 10))
        return _interleave_by_city(page_tasks, group_tasks)
    # modo "só aluguéis" (teste antigo): primeiro TODOS os sites, lidos inteiros; depois os grupos do Facebook
    if list(s.get("run_modules") or []) == ["home"]:
        for t in page_tasks:
            t["scroll_rounds"] = int(s.get("home_page_scroll_rounds", 10))
        return page_tasks + group_tasks
    # modo completo: intercala 2 grupos, 1 busca, 2 grupos, 1 busca...
    tasks, gi, pi = [], 0, 0
    while gi < len(group_tasks) or pi < len(page_tasks):
        for _ in range(2):
            if gi < len(group_tasks):
                tasks.append(group_tasks[gi]); gi += 1
        if pi < len(page_tasks):
            tasks.append(page_tasks[pi]); pi += 1
    return tasks


REVIEW_SITES = {"idealista.com": "https://www.idealista.com/", "milanuncios.com": "https://www.milanuncios.com/",
                "wallapop.com": "https://es.wallapop.com/"}
CHECK_SITES = {**REVIEW_SITES, "fotocasa.es": "https://www.fotocasa.es/es/", "habitaclia.com": "https://www.habitaclia.com/"}


def check_tasks(batch=8):
    """SERVIA Home, checagem diária: reabre TODOS os anúncios no ar (com telefone e de terceiros) para ver se ainda
    estão publicados; o que saiu do ar vai para 'Em revisão' e some para o cliente. Facebook não dá para checar."""
    rows = db.query("SELECT id, url, platform FROM opportunities WHERE COALESCE(module,'servicos')='home' "
                    "AND url LIKE 'http%' AND COALESCE(status,'nova') NOT IN ('arquivada','alugada','alugada_auto','revisao') "
                    "ORDER BY COALESCE(reviewed_at,''), id")
    by = {}
    for r in rows:
        site = next((k for k in CHECK_SITES if k in (r["platform"] or "") or k in (r["url"] or "")), None)
        if site:
            by.setdefault(site, []).append({"id": r["id"], "url": r["url"]})
    groups = []
    for site, lst in by.items():
        groups.append([(site, lst[i:i + batch]) for i in range(0, len(lst), batch)])
    tasks = []
    # alterna os sites (idealista, wallapop, fotocasa, ...) para nenhum site receber muitas visitas seguidas
    while any(groups):
        for g in groups:
            if g:
                site, part = g.pop(0)
                tasks.append({"type": "page", "key": f"k:{site}:{part[0]['id']}", "module": "home", "url": CHECK_SITES[site],
                              "name": f"Checagem {site} ({len(part)})", "scroll_rounds": 0,
                              "city": "__review__:" + json.dumps(part), "strict": False, "cities": None})
    return tasks


def review_tasks(batch=8):
    """SERVIA Home: reabre uma vez os anúncios já salvos dos portais para pegar 2 fotos e ver se ainda estão no ar.
    A lista vai dentro de 'city' (a extensão instalada já repassa esse campo para o leitor)."""
    rows = db.query("SELECT id, url, platform FROM opportunities WHERE COALESCE(module,'servicos')='home' AND reviewed_at IS NULL "
                    "AND (images IS NULL OR images='[]') AND url LIKE 'http%' AND COALESCE(status,'nova') NOT IN "
                    "('arquivada','alugada','alugada_auto','revisao') ORDER BY id")
    by = {}
    for r in rows:
        site = next((k for k in REVIEW_SITES if k in (r["platform"] or "") or k in (r["url"] or "")), None)
        if site:
            by.setdefault(site, []).append({"id": r["id"], "url": r["url"]})
    tasks = []
    for site, lst in by.items():
        for i in range(0, len(lst), batch):
            part = lst[i:i + batch]
            tasks.append({"type": "page", "key": f"r:{site}:{part[0]['id']}", "module": "home", "url": REVIEW_SITES[site],
                          "name": f"Revisão de fotos {site} ({len(part)})", "scroll_rounds": 0,
                          "city": "__review__:" + json.dumps(part), "strict": False, "cities": None})
    return tasks


def apply_review(items):
    """Resultado da revisão: grava as fotos; anúncio que saiu do ar vai para 'Em revisão' (some para o cliente)."""
    from .media import save_images
    n_img = n_gone = 0
    for it in items:
        try:
            oid = int(it.get("id"))
        except (TypeError, ValueError):
            continue
        if not it.get("ok"):
            continue
        upd = {"reviewed_at": db.now_iso()}
        if it.get("gone"):
            upd["status"] = "revisao"
            n_gone += 1
        db.update("opportunities", oid, upd)
        if it.get("images") and not it.get("gone"):
            cur = db.one("SELECT images FROM opportunities WHERE id=?", (oid,))
            if not cur or not db.jload(cur.get("images"), []):    # checagem diária: só baixa se ainda não tem foto
                save_images(oid, it["images"])
                n_img += 1
    if n_gone:
        db.log("info", "home", f"Revisão: {n_gone} anúncio(s) saíram do ar e foram para 'Em revisão'")
    return {"fetched": len(items), "new": 0, "merged": 0, "updated": n_img, "known": 0, "discarded": 0, "review_gone": n_gone}


def _interleave_by_city(page_tasks, group_tasks):
    """SERVIA Home: cidade por cidade, alternando site e Facebook (idealista quartos → grupo da cidade → idealista pisos →
    outro grupo → Milanuncios → ...). O site "descansa" enquanto o robô lê o Facebook, e cada cidade fica completa
    antes de passar para a próxima. Ordem: cada cidade principal seguida dos pueblos da mesma província."""
    from .home import CITIES
    order = []
    for n, prov, main, *_ in CITIES:
        if main:
            order.append(n)
            order += [m for m, p2, mn, *_ in CITIES if not mn and p2 == prov]
    order += [n for n, *_ in CITIES if n not in order]
    portals = {c: [] for c in order}
    groups = {c: [] for c in order}
    rest_p, rest_g = [], []
    for t in page_tasks:
        c = t.get("city") or ((t.get("cities") or [None])[0])
        (portals[c] if c in portals else rest_p).append(t)
    for g in group_tasks:
        c = (g.get("region") or "").strip()
        (groups[c] if c in groups else rest_g).append(g)
    def mix_sites(ps):   # dentro da cidade, alterna os sites também (idealista, milanuncios, wallapop, idealista...)
        from urllib.parse import urlparse
        by = {}
        for t in ps:
            by.setdefault(urlparse(t["url"]).hostname, []).append(t)
        lists, res = list(by.values()), []
        while any(lists):
            for l in lists:
                if l:
                    res.append(l.pop(0))
        return res
    out = []
    for c in order:
        ps, gs = mix_sites(portals[c]), groups[c]
        for i in range(max(len(ps), len(gs))):
            if i < len(ps):
                out.append(ps[i])
            if i < len(gs):
                out.append(gs[i])
    # o que não é de nenhuma das 22 cidades (ex.: grupos de Torrevieja) fica no fim, também intercalado
    for i in range(max(len(rest_p), len(rest_g))):
        if i < len(rest_p):
            out.append(rest_p[i])
        if i < len(rest_g):
            out.append(rest_g[i])
    return out


def _build_tasks(s, advance):
    mods = run_modules(s)
    groups = db.query("SELECT id, name, url, membership, region, category_slug, last_read_at, deep_reads, last_read_count, "
                      "COALESCE(module,'servicos') AS module FROM fb_groups WHERE active=1 ORDER BY id")
    # dentro de cada módulo, Alicante capital primeiro
    groups.sort(key=lambda g: (0 if (g["region"] or "").strip().lower() == "alicante" else 1, g["id"]))
    pages = []
    wa = []
    for src in db.query("SELECT config, COALESCE(module,'servicos') AS module FROM sources WHERE connector='extension' AND active=1"):
        cfg = db.jload(src["config"], {}) or {}
        if cfg.get("platform") == "whatsapp":
            if cfg.get("groups"):
                wa.append({"type": "whatsapp", "key": f"w:{src['module']}", "module": src["module"],
                           "name": "WhatsApp", "groups": cfg["groups"]})
            continue
        if cfg.get("builtin") and config.IS_HOME:
            from .home import portal_pages
            pages += [(pg, src["module"]) for pg in portal_pages(cfg["builtin"])]
        pages += [(u, src["module"]) for u in cfg.get("urls", [])]
    groups = [g for g in groups if g["module"] in mods]
    pages = [p_ for p_ in pages if p_[1] in mods]
    wa = [w for w in wa if w["module"] in mods]
    fb = _ext_source("facebook")
    tasks = _ext_tasks(s, pages, groups, fb, advance) + wa
    if config.IS_HOME and s.get("round_kind") == "check":
        tasks = check_tasks()          # rodada de checagem: só confere se os anúncios ainda estão no ar
    elif config.IS_HOME:
        tasks = review_tasks() + tasks
    if config.IS_HOME:
        for t in tasks:
            t["module"] = "home"
            t["known_stop"] = 0 if str(t.get("key", "")).startswith(("r:", "k:")) else int(s.get("home_known_stop", 10))
            t["max_details"] = int(t["max_details"]) if "max_details" in t else int(s.get("home_max_details", 40))
    return tasks


@need_key
async def ext_config(request):
    s = db.all_settings()
    fb = _ext_source("facebook")
    cycle = request.query_params.get("cycle") == "1"
    tasks = []
    if s.get("engine_state") == "rodando":
        # rodada em andamento (pausada antes): continua de onde parou
        tasks = s.get("ext_pending") or []
        if cycle and not tasks:
            if config.IS_HOME and s.get("round_once") and s.get("round_built"):
                ENGINE.finish_round()      # a lista da rodada acabou
            else:
                tasks = _build_tasks(s, True)
                db.set_setting("ext_pending", tasks)
                if config.IS_HOME:
                    db.set_setting("round_built", True)
                    if not tasks:
                        ENGINE.finish_round()
    return J({"mode": config.APP_MODE, "phase": "carga_inicial" if not fb["last_success_at"] else "continuo", "initial_days": s.get("initial_days", 3),
              "scroll_rounds": s.get("extension_scroll_rounds", 6),
              "delay_seconds": s.get("extension_delay_seconds", [2.5, 5]),
              "cycle_minutes": s.get("extension_cycle_minutes", 2),
              "collect_active": s.get("engine_state") == "rodando",
              "engine_state": s.get("engine_state"),
              "groups": db.query("SELECT id, name FROM fb_groups WHERE active=1"),
              "last_success_at": fb["last_success_at"],
              "tasks": tasks, "selectors": s.get("extension_selectors") or DEFAULT_SELECTORS})


@need_key
async def ext_task_done(request):
    """A extensão avisa que terminou uma tarefa: sai da lista da rodada (é assim que o Pausar retoma do ponto)."""
    b = await body(request)
    pend = db.get_setting("ext_pending") or []
    left = [t for t in pend if t.get("key") != b.get("key")]
    req = db.get_setting("captcha_requeue") or []
    if b.get("key") in req:   # página que deu captcha: volta para o fim da fila (tenta de novo depois)
        left += [t for t in pend if t.get("key") == b.get("key")]
        db.set_setting("captcha_requeue", [k for k in req if k != b.get("key")])
    db.set_setting("ext_pending", left)
    # só encerra a rodada se a lista desta rodada já foi montada e esvaziou (uma tarefa antiga que termina
    # logo depois de "Fazer uma rodada agora" não pode encerrar a rodada nova)
    if (config.IS_HOME and pend and not left and db.get_setting("round_once") and db.get_setting("round_built")
            and db.get_setting("engine_state") == "rodando"):
        ENGINE.finish_round()
    return J({"left": len(left)})


@need_key
async def ext_known(request):
    """Anúncios que o robô já viu neste site (últimos 30 dias): a extensão não abre de novo e, depois de 10 seguidos
    numa lista ordenada pelas mais novas, para de descer (o resto já foi lido nas rodadas anteriores)."""
    host = (request.query_params.get("host") or "").replace("www.", "").lower()
    if not host:
        return J({"urls": []})
    since = (start_of_day_utc(30)).isoformat()
    like = f"%{host}%"
    urls = [r["url"] for r in db.query("SELECT url FROM opportunity_sources WHERE url LIKE ? AND discovered_at>=?", (like, since))]
    urls += [r["url"] for r in db.query("SELECT url FROM discards WHERE url LIKE ? AND at>=? AND reason<>'sem_informacao'",
                                         (like, since))]
    return J({"urls": list(dict.fromkeys(u for u in urls if u))})


@need_key
async def ext_script(request):
    """O 'leitor' (extractor.js) vem do servidor: melhorias chegam pelo Atualizar sistema, sem baixar a extensão."""
    from . import config
    code = (config.BASE_DIR / "extension" / "extractor.js").read_text(encoding="utf-8")
    import hashlib
    ver = hashlib.sha1(code.encode()).hexdigest()[:10]
    db.insert("extension_events", {"api_key_id": request.state.key["id"], "at": db.now_iso(), "kind": "leitor",
                                   "detail": json.dumps({"version": ver})})
    return J({"version": ver, "code": code})


@need_key
async def ext_status(request):
    """Consulta rápida antes de cada grupo/busca: a extensão para se o painel pausou ou parou o robô."""
    return J({"state": db.get_setting("engine_state", "parado")})


@need_user
async def run_mode(request):
    return J({"run_modules": run_modules(),
              "state": db.get_setting("engine_state"), "pending": len(db.get_setting("ext_pending") or [])})


@need_key
async def ext_ingest(request):
    b = await body(request)
    items = b.get("items") or []
    platform = b.get("platform") or "facebook"
    module = b.get("module") or "servicos"
    src = _ext_source(platform, module)
    if not src["active"]:
        return J({"error": "fonte desativada no painel"}, 409)
    # site pediu captcha: a página volta para o fim da fila e o robô segue com os outros sites
    cap = [it for it in items if it.get("_captcha")]
    items = [it for it in items if not it.get("_captcha")]
    host = (urlparse(b.get("page") or "").hostname or "").replace("www.", "").replace("es.", "")
    if cap:
        sites = db.get_setting("captcha_sites") or {}
        sites[host] = db.now_iso()
        db.set_setting("captcha_sites", sites)
        req = db.get_setting("captcha_requeue") or []
        key = next((t.get("key") for t in (db.get_setting("ext_pending") or []) if t.get("url") == b.get("page")), None)
        if key and key not in req:
            db.set_setting("captcha_requeue", req + [key])
        db.log("warn", "extensão", f"{host} pediu captcha: a página ficou para depois. Abra {host} no Chrome e resolva.")
    elif host and items:
        sites = db.get_setting("captcha_sites") or {}
        if sites.pop(host, None):
            db.set_setting("captcha_sites", sites)
    if not items:
        return J({"fetched": 0, "new": 0, "merged": 0, "captcha": bool(cap)})
    rev = [it for it in items if it.get("_review")]
    if rev:   # revisão de fotos: não passa pelos filtros, só atualiza os anúncios
        st = apply_review(rev)
        db.insert("extension_events", {"api_key_id": request.state.key["id"], "at": db.now_iso(), "kind": "revisao",
                                       "detail": json.dumps(st)})
        return J(st)
    for it in items:
        it.setdefault("platform", platform)
        it["_page"] = b.get("page")
    run_id = db.insert("search_runs", {"source_id": src["id"], "started_at": db.now_iso(), "status": "rodando",
                                       "phase": db.get_setting("phase")})
    st = await run_in_threadpool(ingest, items, src, None, module)
    if b.get("group_id"):
        db.execute("UPDATE fb_groups SET last_read_at=?, last_read_count=?, deep_reads=COALESCE(deep_reads,0)+? WHERE id=?",
                   (db.now_iso(), len(items), 1 if b.get("deep") else 0, int(b["group_id"])))
    db.update("search_runs", run_id, {"status": "ok", "finished_at": db.now_iso(), "fetched": st["fetched"],
                                      "new_count": st["new"], "merged": st["merged"], "discarded": st["discarded"],
                                      "error": f"extensão: {b.get('page') or ''}"[:300]})
    db.execute("UPDATE sources SET last_run_at=?, last_success_at=?, last_error=NULL, consecutive_failures=0, "
               "status='funcionando', items_total=items_total+? WHERE id=?",
               (db.now_iso(), db.now_iso(), st["new"], src["id"]))
    db.insert("extension_events", {"api_key_id": request.state.key["id"], "at": db.now_iso(), "kind": "ingest",
                                   "detail": json.dumps({**{k: v for k, v in st.items() if k != "new_ids"}, "host": host,
                                                         "com_foto": sum(1 for it in items if it.get("images"))})})
    st.pop("new_ids", None)
    return J(st)


@need_key
async def ext_actions(request):
    rows = db.query("SELECT a.*, g.name AS group_name, g.url AS group_url FROM automation_actions a "
                    "LEFT JOIN fb_groups g ON g.id=a.group_id WHERE a.status='pendente' AND a.mode='extension' "
                    "ORDER BY a.id LIMIT 5")
    for r in rows:
        db.update("automation_actions", r["id"], {"status": "em_execucao", "executed_by": "extensao",
                                                  "updated_at": db.now_iso()})
    return J(rows)


@need_key
async def ext_action_result(request):
    b = await body(request)
    st = b.get("status")
    if st not in automation.STATUS:
        return J({"error": "status inválido"}, 400)
    db.update("automation_actions", pid(request), {"status": st, "result": (b.get("result") or "")[:500],
                                                   "updated_at": db.now_iso()})
    return J({"ok": True})


@need_key
async def ext_event(request):
    b = await body(request)
    db.insert("extension_events", {"api_key_id": request.state.key["id"], "at": db.now_iso(),
                                   "kind": b.get("kind", "log"), "detail": json.dumps(b, ensure_ascii=False)[:2000]})
    if b.get("kind") == "error":
        db.log("error", "extensao", b.get("message", "erro na extensão")[:300], b.get("detail"))
    return J({"ok": True})


@need_user
async def ext_events(request):
    return J(db.query("SELECT e.*, k.name AS key_name FROM extension_events e LEFT JOIN api_keys k ON k.id=e.api_key_id "
                      "ORDER BY e.id DESC LIMIT 200"))


@need_admin
async def reset_data(request):
    """Apaga os dados de pesquisa (Serviços e Home) e zera a memória de leitura. Mantém configurações, grupos,
    fontes, cidades, usuários, chaves e o aprendizado (👎/👍)."""
    for t in ("opportunity_sources", "opportunity_history", "opportunities", "discards", "search_runs",
              "extension_events", "source_candidates"):
        db.execute(f"DELETE FROM {t}")
    db.execute("UPDATE fb_groups SET last_read_at=NULL, last_read_count=NULL, deep_reads=0")
    db.execute("UPDATE sources SET last_run_at=NULL, last_success_at=NULL, last_error=NULL, consecutive_failures=0, items_total=0")
    for k, v in (("ext_pending", []), ("ext_group_cursor", 0), ("ext_page_cursor", 0), ("phase", "carga_inicial")):
        db.set_setting(k, v)
    db.log("info", "sistema", f"Dados de pesquisa apagados por {request.state.user['username']}")
    return J({"ok": True})


@need_admin
async def system_update(request):
    """Baixa a versão mais nova do GitHub e reinicia os dois robôs (SERVIA Serviços e SERVIA Home)."""
    import os
    import subprocess
    import threading
    r = subprocess.run(["git", "-C", str(config.BASE_DIR), "pull", "--ff-only"], capture_output=True, text=True, timeout=120)
    out = (r.stdout + r.stderr).strip()
    db.log("info" if r.returncode == 0 else "error", "sistema", "Atualização pelo painel", out[:1000])
    if r.returncode == 0 and "Already up to date" not in out and "Já está atualizado" not in out:
        pip = config.BASE_DIR / "venv/bin/pip"
        if pip.exists():
            subprocess.run([str(pip), "install", "-q", "-r", str(config.BASE_DIR / "requirements.txt")], timeout=600)
        p = subprocess.run(["bash", str(config.BASE_DIR / "scripts/post_update.sh"), "restart"],
                           capture_output=True, text=True, timeout=60)
        db.log("info", "sistema", "Pós-atualização", (p.stdout + p.stderr)[:500])
        if p.returncode != 0:   # sem systemd-run: reinicia só este processo (o systemd sobe de novo)
            threading.Timer(1.5, lambda: os._exit(0)).start()
        return J({"ok": True, "restarting": True, "log": out})
    return J({"ok": r.returncode == 0, "restarting": False, "log": out})


async def health(request):
    return PlainTextResponse("ok")


routes = [
    Route("/health", health),
    Route("/api/system/update", system_update, methods=["POST"]),
    Route("/api/system/reset_data", reset_data, methods=["POST"]),
    Route("/api/login", login, methods=["POST"]),
    Route("/api/setup", setup_status),
    Route("/api/setup", setup, methods=["POST"]),
    Route("/api/logout", logout, methods=["POST"]),
    Route("/api/me", me),
    Route("/api/me/password", change_password, methods=["POST"]),
    Route("/api/security", security_info),
    Route("/api/security/email_key", security_email_key, methods=["POST"]),
    Route("/api/stats", stats),
    Route("/api/home/summary", home_summary),
    Route("/api/home/only", home_only, methods=["POST"]),
    Route("/api/home/clear_nophone", home_clear_nophone, methods=["POST"]),
    Route("/api/home/run_now", home_run_now, methods=["POST"]),
    Route("/api/home/review_now", home_review_now, methods=["POST"]),
    Route("/api/home/captcha_clear", home_captcha_clear, methods=["POST"]),
    Route("/api/home/backups", home_backups),
    Route("/api/home/backup_now", home_backup_now, methods=["POST"]),
    Route("/api/home/backup_config", home_backup_config, methods=["POST"]),
    Route("/api/home/backups/{name}", home_backup_file),
    Route("/api/home/media_test", home_media_test, methods=["POST"]),
    Route("/api/home/add_platforms", home_add_platforms, methods=["POST"]),
    Route("/api/mode", mode),
    Route("/api/ext/known", ext_known),
    Route("/api/run_mode", run_mode),
    Route("/api/engine/{action}", engine_ctl, methods=["GET", "POST"]),
    Route("/api/opportunities", opportunities),
    Route("/api/opportunities.csv", opportunities_csv),
    Route("/api/opportunities/seen", mark_all_seen, methods=["POST"]),
    Route("/api/opportunities/reclassify", reclassify, methods=["POST"]),
    Route("/api/opportunities/{id:int}/feedback", feedback, methods=["POST"]),
    Route("/api/opportunities/{id:int}", opportunity, methods=["GET", "PATCH", "DELETE"]),
    Route("/api/connectors", connectors),
    Route("/api/sources/{id:int}/run", source_run, methods=["POST"]),
    Route("/api/discovery/run", discovery_run, methods=["POST"]),
    Route("/api/source_candidates/{id:int}/promote", candidate_promote, methods=["POST"]),
    Route("/api/settings", settings, methods=["GET", "PUT"]),
    Route("/api/logs", logs),
    Route("/api/runs", runs),
    Route("/api/discards", discards),
    Route("/api/discards/{id:int}/restore", discard_restore, methods=["POST"]),
    Route("/api/users", users, methods=["GET", "POST"]),
    Route("/api/users/{id:int}", user_item, methods=["PATCH", "DELETE"]),
    Route("/api/api_keys", api_keys, methods=["GET", "POST"]),
    Route("/api/api_keys/{id:int}", api_key_item, methods=["DELETE"]),
    Route("/api/automation_tasks/{id:int}/run", task_run, methods=["POST"]),
    Route("/api/actions", actions),
    Route("/api/actions/{id:int}", action_item, methods=["PATCH"]),
    Route("/api/extension/events", ext_events),
    Route("/api/ext/config", ext_config),
    Route("/api/ext/ingest", ext_ingest, methods=["POST"]),
    Route("/api/ext/status", ext_status),
    Route("/api/ext/script", ext_script),
    Route("/api/ext/task_done", ext_task_done, methods=["POST"]),
    Route("/api/ext/actions", ext_actions),
    Route("/api/ext/actions/{id:int}", ext_action_result, methods=["POST"]),
    Route("/api/ext/event", ext_event, methods=["POST"]),
    Route("/api/{table}", crud_list, methods=["GET", "POST"]),
    Route("/api/{table}/{id:int}", crud_item, methods=["GET", "PATCH", "PUT", "DELETE"]),
]
