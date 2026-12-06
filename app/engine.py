"""Motor do SERVIIA: agenda e executa os conectores em paralelo, isolados.
Controlado pelo painel (iniciar / pausar / reiniciar). Roda no servidor, independente do navegador."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from . import config, db
from .connectors import REGISTRY, NeedsCredentials
from . import classifier
from .pipeline import Context, process


def _now():
    return datetime.now(timezone.utc)


def ingest(items, source, phase=None, module=None):
    """Processa uma lista de publicações (de um conector ou da extensão). Retorna estatísticas."""
    ctx = Context(source=source, phase=phase, module="home" if config.IS_HOME else module)
    # contexto do outro módulo: aluguel achado em grupo de serviços vai pro Home, e vice-versa
    other = "home" if ctx.module == "servicos" else "servicos"
    ctx_other = Context(source=dict(source or {}, module=other), phase=phase, module=other)
    from .home import classify_home
    stats = {"fetched": len(items), "new": 0, "merged": 0, "updated": 0, "known": 0, "discarded": 0,
             "new_ids": [], "to_home": 0, "to_services": 0}
    for it in items:
        try:
            if config.IS_HOME:   # robô do SERVIA Home: tudo é avaliado só como aluguel
                res, ref = process(ctx, it)
                stats = _count(stats, res, ref)
                continue
            target = ctx
            svc_ctx = ctx if ctx.module == "servicos" else ctx_other
            home_ctx = ctx if ctx.module == "home" else ctx_other
            c = classifier.classify_rules(it.get("title"), it.get("text"), svc_ctx.cats, svc_ctx.locs)
            acc = ctx.s.get("accepted_intents", ["procura_profissional", "pedido_orcamento"])
            is_service = bool(c["category_slug"]) and c["intent"] in acc
            h = classify_home(it.get("title"), it.get("text"), ctx.locs)
            is_rent = h["intent"] == "aluga" and bool(h["category_slug"])
            # pedido de serviço/vaga vai para Serviços; aluguel (sem cara de serviço) vai para o Home
            if is_service:
                target = svc_ctx
            elif is_rent:
                target = home_ctx
            if target is not ctx:
                stats["to_home" if target.module == "home" else "to_services"] += 1
            res, ref = process(target, it)
        except Exception as e:
            db.log("error", "pipeline", f"Erro ao processar item de {source.get('name')}", f"{e!r} {it.get('url')}")
            stats["discarded"] += 1
            continue
        stats = _count(stats, res, ref)
    return stats


def _count(stats, res, ref):
    if res == "nova":
        stats["new"] += 1
        stats["new_ids"].append(ref)
    elif res == "fundida":
        stats["merged"] += 1
    elif res == "atualizada":
        stats["updated"] += 1
    elif res == "conhecida":
        stats["known"] += 1
    else:
        stats["discarded"] += 1
    return stats


def run_source(source_id, manual=False):
    src = db.one("SELECT * FROM sources WHERE id=?", (source_id,))
    if not src:
        return None
    cls = REGISTRY.get(src["connector"])
    phase = db.get_setting("phase", "carga_inicial")
    run_id = db.insert("search_runs", {"source_id": source_id, "started_at": db.now_iso(),
                                       "status": "rodando", "phase": phase})
    db.update("sources", source_id, {"last_run_at": db.now_iso()})
    try:
        if not cls:
            raise RuntimeError(f"Conector '{src['connector']}' não existe")
        if cls.push_only:
            db.update("search_runs", run_id, {"status": "ok", "finished_at": db.now_iso(),
                                              "error": "fonte alimentada pela extensão"})
            return {"push_only": True}
        ctx = Context(source=src, phase=phase)
        items = cls(src, ctx).fetch()
        st = ingest(items, src, phase)
        db.update("search_runs", run_id, {"status": "ok", "finished_at": db.now_iso(), "fetched": st["fetched"],
                                          "new_count": st["new"], "merged": st["merged"],
                                          "discarded": st["discarded"]})
        db.execute("UPDATE sources SET last_success_at=?, last_error=NULL, consecutive_failures=0, "
                   "items_total=items_total+?, status=CASE WHEN status IN ('com_falha','em_analise','aguardando_credenciais','identificado') "
                   "THEN 'funcionando' ELSE status END WHERE id=?", (db.now_iso(), st["new"], source_id))
        db.log("info", "motor", f"{src['name']}: {st['fetched']} lidos, {st['new']} novas, "
                                f"{st['merged']} fundidas, {st['discarded']} descartadas")
        return st
    except NeedsCredentials as e:
        db.update("search_runs", run_id, {"status": "credenciais", "finished_at": db.now_iso(), "error": str(e)})
        db.update("sources", source_id, {"status": "aguardando_credenciais", "last_error": str(e)})
        return {"error": str(e)}
    except Exception as e:
        err = f"{type(e).__name__}: {e}"[:800]
        fails = (src["consecutive_failures"] or 0) + 1
        limit = int(db.get_setting("failures_to_mark_failed", 3))
        db.update("search_runs", run_id, {"status": "erro", "finished_at": db.now_iso(), "error": err})
        db.update("sources", source_id, {"last_error": err, "consecutive_failures": fails,
                                         **({"status": "com_falha"} if fails >= limit else {})})
        db.log("error", "motor", f"Falha na fonte {src['name']}", err)
        return {"error": err}


class Engine:
    def __init__(self):
        self._thread = None
        self._stop = threading.Event()
        self.running_now = set()
        self._lock = threading.Lock()
        self.last_cycle = None

    # ---- controle
    def boot(self):
        """Sobe a thread do motor (o estado decide se pesquisa ou não)."""
        if not self._thread or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="serviia-engine", daemon=True)
            self._thread.start()

    def shutdown(self):
        self._stop.set()

    def start(self):
        # SERVIA Home: "Iniciar" faz uma rodada completa (se estava pausado, continua a mesma rodada)
        if config.IS_HOME and db.get_setting("engine_state") != "pausado":
            return self.start_round("Iniciar no painel")
        db.set_setting("engine_state", "rodando")
        self.boot()
        db.log("info", "motor", "Robô iniciado")

    def pause(self):
        """Pausa onde está: a lista da rodada fica guardada e o Iniciar continua dali."""
        db.set_setting("engine_state", "pausado")
        db.log("info", "motor", "Robô pausado (continua de onde parou ao clicar em Iniciar)")

    def stop(self):
        """Encerra: descarta a rodada em andamento. Iniciar depois começa do zero."""
        db.set_setting("engine_state", "parado")
        db.set_setting("ext_pending", [])
        db.log("info", "motor", "Robô parado (Iniciar começa do zero)")

    def restart(self, reset_initial=False):
        """Começa a volta do zero."""
        db.set_setting("ext_pending", [])
        db.set_setting("ext_group_cursor", 0)
        db.set_setting("ext_page_cursor", 0)
        if reset_initial:
            db.set_setting("phase", "carga_inicial")
            db.execute("UPDATE sources SET last_success_at=NULL")
            db.execute("UPDATE fb_groups SET deep_reads=0, last_read_at=NULL")
        self.start()
        db.log("info", "motor", "Robô reiniciado" + (" com nova carga inicial" if reset_initial else ""))

    def _captcha_alerts(self):
        """Aviso de captcha some sozinho depois de 3 horas (a aba já foi fechada e o robô tenta de novo depois)."""
        from datetime import datetime, timedelta, timezone
        sites = db.get_setting("captcha_sites") or {}
        lim = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        fresh = {k: v for k, v in sites.items() if (v or "") >= lim}
        if fresh != sites:
            db.set_setting("captcha_sites", fresh)
        return fresh

    def status(self):
        return {"state": db.get_setting("engine_state", "parado"), "phase": db.get_setting("phase"),
                "mode": config.APP_MODE, "round_once": bool(db.get_setting("round_once")),
                "captcha_sites": self._captcha_alerts(),
                "next_slot": self.next_slot() if config.IS_HOME else None,
                "pending": len(db.get_setting("ext_pending") or []),
                "thread_alive": bool(self._thread and self._thread.is_alive()),
                "running_sources": sorted(self.running_now), "last_cycle": self.last_cycle}

    # ---- laço principal
    def _due(self, src, default_interval):
        if src["id"] in self.running_now:
            return False
        if not src["last_run_at"]:
            return True
        iv = src["interval_minutes"] or default_interval
        return datetime.fromisoformat(src["last_run_at"]) + timedelta(minutes=iv) <= _now()

    def _run_guarded(self, sid):
        try:
            run_source(sid)
        finally:
            with self._lock:
                self.running_now.discard(sid)

    def cycle(self):
        s = db.all_settings()
        srcs = db.query("SELECT * FROM sources WHERE active=1")
        mods = run_modules(s)
        pull = [x for x in srcs if x["connector"] in REGISTRY and not REGISTRY[x["connector"]].push_only
                and (x.get("module") or "servicos") in mods]
        due = [x for x in pull if self._due(x, int(s.get("default_interval_minutes", 15)))]
        timeout = int(s.get("source_timeout_seconds", 90))
        if due:
            with ThreadPoolExecutor(max_workers=int(s.get("max_workers", 4))) as pool:
                futs = {}
                for x in due:
                    with self._lock:
                        self.running_now.add(x["id"])
                    futs[pool.submit(self._run_guarded, x["id"])] = x
                for f, x in futs.items():
                    try:
                        f.result(timeout=timeout * 3)
                    except FutTimeout:
                        db.log("warn", "motor", f"Fonte {x['name']} excedeu o tempo")
        # fim da carga inicial: todas as fontes ativas de busca já rodaram ao menos uma vez
        if s.get("phase") == "carga_inicial" and pull and all(
                db.one("SELECT last_success_at FROM sources WHERE id=?", (x["id"],))["last_success_at"] for x in pull):
            db.set_setting("phase", "continuo")
            db.log("info", "motor", "Carga inicial concluída — modo contínuo (somente publicações novas)")
        self.last_cycle = db.now_iso()
        self._maintenance(s)

    def _maintenance(self, s):
        last = db.get_setting("last_retention_run")
        if last and datetime.fromisoformat(last) > _now() - timedelta(hours=12):
            return
        days = int(s.get("retention_days") or 0)
        if days > 0:
            cut = (_now() - timedelta(days=days)).isoformat()
            n = db.execute("DELETE FROM discards WHERE at<?", (cut,))
            old = [r["id"] for r in db.query("SELECT id FROM opportunities WHERE discovered_at<?", (cut,))]
            for oid in old:
                delete_opportunity(oid)
            db.execute("DELETE FROM activity_log WHERE at<?", (cut,))
            if n or old:
                db.log("info", "retencao", f"Retenção: {len(old)} oportunidades e {n} descartes removidos")
        db.set_setting("last_retention_run", db.now_iso())

    # ---- SERVIA Home: uma rodada completa em cada horário (9h, 15h, 20h da Espanha)
    def start_round(self, why="manual", kind="busca"):
        """Começa UMA rodada: a extensão lê todas as páginas e grupos e, no fim, o robô volta a esperar o próximo horário.
        kind="check": rodada de checagem (só confere se os anúncios ainda estão no ar)."""
        db.set_setting("round_kind", kind)
        db.set_setting("ext_pending", [])
        db.set_setting("round_built", False)
        db.set_setting("round_once", True)
        db.set_setting("round_started_at", db.now_iso())
        db.set_setting("engine_state", "rodando")
        self.boot()
        db.log("info", "motor", f"Rodada iniciada ({why})")

    def finish_round(self):
        db.set_setting("round_kind", "busca")
        db.set_setting("round_once", False)
        db.set_setting("round_built", False)
        db.set_setting("engine_state", "parado")
        db.set_setting("ext_pending", [])
        if db.get_setting("phase") == "carga_inicial":
            db.set_setting("phase", "continuo")
        db.log("info", "motor", "Rodada concluída — aguardando o próximo horário")

    def _schedule_tick(self):
        from .dates import TZ, now_local
        times = db.get_setting("home_schedule") or []
        if not times or not db.get_setting("schedule_enabled", True):
            return
        now = now_local()
        last = db.get_setting("last_scheduled_slot")
        for t in times:
            try:
                h, m = [int(x) for x in str(t).split(":")[:2]]
            except ValueError:
                continue
            slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
            key = slot.strftime("%Y-%m-%d %H:%M")
            # vale até 2 h depois do horário (servidor reiniciou, etc.)
            if slot <= now < slot + timedelta(hours=2) and (last or "") < key:
                db.set_setting("last_scheduled_slot", key)
                if db.get_setting("engine_state") == "rodando" and db.get_setting("round_kind") == "check":
                    # a busca tem prioridade: a checagem para aqui e continua amanhã de onde parou
                    db.log("info", "motor", f"Horário {t}: checagem interrompida para começar a busca")
                    self.finish_round()
                if db.get_setting("engine_state") == "rodando":
                    db.log("info", "motor", f"Horário {t}: a rodada anterior ainda está em andamento")
                    return
                self.start_round(f"horário {t}")
                return

    def _check_tick(self):
        """Checagem diária (ex.: 7h da Espanha): confere se os anúncios ainda estão no ar. Desligada até ativar."""
        from .dates import now_local
        if not db.get_setting("home_check_enabled", False):
            return
        t = db.get_setting("home_check_time") or "07:00"
        try:
            h, m = [int(x) for x in str(t).split(":")[:2]]
        except ValueError:
            return
        now = now_local()
        slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
        key = slot.strftime("%Y-%m-%d %H:%M")
        if slot <= now < slot + timedelta(hours=2) and (db.get_setting("last_check_slot") or "") < key:
            db.set_setting("last_check_slot", key)
            if db.get_setting("engine_state") == "rodando":
                db.log("info", "motor", f"Checagem das {t}: o robô está buscando; a checagem fica para amanhã")
                return
            self.start_round(f"checagem das {t}", kind="check")

    def next_slot(self):
        from .dates import now_local
        times = sorted(db.get_setting("home_schedule") or [])
        now = now_local()
        for d in range(0, 2):
            for t in times:
                try:
                    h, m = [int(x) for x in str(t).split(":")[:2]]
                except ValueError:
                    continue
                slot = (now + timedelta(days=d)).replace(hour=h, minute=m, second=0, microsecond=0)
                if slot > now:
                    return slot.isoformat()
        return None

    def _loop(self):
        while not self._stop.is_set():
            if config.IS_HOME:
                try:
                    self._schedule_tick()
                    self._check_tick()
                except Exception as e:
                    db.log("error", "motor", "Erro no agendamento", repr(e))
            state = db.get_setting("engine_state", "parado")
            if state == "rodando":
                try:
                    self.cycle()
                except Exception as e:
                    db.log("error", "motor", "Erro no ciclo", repr(e))
            try:
                from . import automation
                automation.tick()
            except Exception as e:
                db.log("error", "automacao", "Erro na automação", repr(e))
            self._stop.wait(20)


def run_modules(s=None):
    """O que este robô percorre. Cada robô só cuida do que é dele."""
    if config.IS_HOME:
        return ["home"]
    return ["servicos"]


def delete_opportunity(oid):
    db.execute("DELETE FROM opportunity_sources WHERE opportunity_id=?", (oid,))
    db.execute("DELETE FROM opportunity_history WHERE opportunity_id=?", (oid,))
    db.execute("DELETE FROM opportunities WHERE id=?", (oid,))


def discover_sources(queries=None):
    """Descoberta de novas fontes: busca sites/fóruns onde pessoas pedem serviços e registra candidatos."""
    import requests
    from bs4 import BeautifulSoup
    from urllib.parse import quote_plus, parse_qs
    from . import config
    queries = queries or ["foro vecinos Alicante busco", "tablon anuncios Alicante servicios demanda",
                          "grupo compra venta Alicante servicios", "busco limpiadora Alicante foro",
                          "anuncios clasificados Alicante empleo hogar", "comunidad expats Alicante forum cleaner"]
    known = {urlparse(s["url"] or "").hostname for s in db.query("SELECT url FROM sources")}
    added = 0
    for q in queries:
        try:
            html = requests.get(f"https://html.duckduckgo.com/html/?q={quote_plus(q)}&kl=es-es", timeout=25,
                                headers={"User-Agent": config.USER_AGENT}).text
        except Exception as e:
            db.log("warn", "descoberta", f"Busca falhou: {q}", repr(e))
            continue
        for r in BeautifulSoup(html, "lxml").select(".result"):
            a = r.select_one("a.result__a")
            if not a:
                continue
            href = a.get("href", "")
            href = parse_qs(urlparse("https:" + href if href.startswith("//") else href).query).get("uddg", [href])[0]
            dom = (urlparse(href).hostname or "").replace("www.", "")
            if not dom or dom in known or db.one("SELECT id FROM source_candidates WHERE domain=?", (dom,)):
                continue
            snip = r.select_one(".result__snippet")
            db.insert("source_candidates", {"domain": dom, "url": href, "title": a.get_text(" ", strip=True)[:200],
                                            "snippet": snip.get_text(" ", strip=True)[:400] if snip else "",
                                            "found_by": q, "status": "identificado", "created_at": db.now_iso()})
            added += 1
        time.sleep(2)
    db.log("info", "descoberta", f"Descoberta de fontes: {added} novos candidatos")
    return added


ENGINE = Engine()
