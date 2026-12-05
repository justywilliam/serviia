"""SERVIA Home: recupera anúncios descartados por engano.
- 'antiga' / 'data_desconhecida' dos portais: a data vinha do texto ('disponible desde el 1 de enero');
- 'sem_telefone': agora entram em 'Anuncios de terceros' (com o link do anúncio).
Roda uma vez, em segundo plano, ao iniciar."""
import threading

from . import db


def recover():
    if db.get_setting("home_recover_v1"):
        return
    from .engine import ingest
    rows = db.query("SELECT id, source_id, platform, url, title, excerpt, reason FROM discards "
                    "WHERE reason IN ('antiga','data_desconhecida','sem_telefone') AND url LIKE 'http%'")
    done = 0
    by_src = {}
    for r in rows:
        if r["reason"] in ("antiga", "data_desconhecida") and r["platform"] in ("facebook", "whatsapp"):
            continue     # no Facebook a data vem do post: o descarte estava certo
        by_src.setdefault(r["source_id"], []).append(r)
    for sid, lst in by_src.items():
        src = db.one("SELECT * FROM sources WHERE id=?", (sid,)) if sid else None
        if not src:
            continue
        items = []
        for r in lst:
            db.execute("DELETE FROM discards WHERE id=?", (r["id"],))
            items.append({"platform": r["platform"], "url": r["url"], "title": r["title"] or "", "text": r["excerpt"] or ""})
        st = ingest(items, src, None, "home")
        done += st.get("new", 0)
    db.set_setting("home_recover_v1", done)
    db.log("info", "home", f"Recuperação de descartados: {done} anúncios voltaram (datas erradas e sem telefone → terceiros)")


def start():
    threading.Thread(target=lambda: _safe(recover), daemon=True).start()


def _safe(fn):
    try:
        fn()
    except Exception as e:
        db.log("error", "home", "Falha na recuperação de descartados", repr(e))
