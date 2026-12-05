"""Pipeline de cada publicação capturada:
limpeza → identificação (id/URL) → data e atualidade → classificação → deduplicação → gravação/descarte.
Nada é excluído silenciosamente: todo descarte vai para a tabela 'discards' com o motivo."""
import re
from datetime import datetime, timedelta, timezone

from . import classifier, db
from .dates import DESCONHECIDA, freshness, parse_date, start_of_day_utc, to_utc_iso
from .textutil import canonical_url, learned_similarity, normalize, similarity, text_hash

DISCARD_REASONS = {
    "sem_informacao": "Texto insuficiente para classificar",
    "antiga": "Publicação fora da janela de atualidade",
    "data_desconhecida": "Data desconhecida (configurado para descartar)",
    "fora_das_categorias": "Sem relação com as categorias configuradas",
    "oferece_servico": "Profissional oferecendo serviço",
    "empresa_anuncia": "Empresa anunciando serviço",
    "publicidade": "Publicidade / spam",
    "conversa": "Apenas conversa, sem intenção de contratar",
    "contratacao_realizada": "Contratação já realizada",
    "indefinido": "Intenção de contratação não identificada",
    "baixa_confianca": "Confiança abaixo do mínimo",
    "duplicada": "Duplicada — fundida em outra oportunidade",
    "sem_link_direto": "Sem link direto da publicação",
    "procura_casa": "Pessoa procurando casa (não está alugando)",
    "venda": "Venda de imóvel",
    "temporada": "Aluguel de temporada / turístico",
    "por_noite": "Aluguel por noite / por dias (turístico)",
    "fora_da_area": "Fora da área do teste",
    "parecido_com_rejeitado": "Parecido com algo que você marcou como 'não é oportunidade'",
    "marcado_pelo_usuario": "Você marcou como 'não é oportunidade'",
    "imobiliaria": "Anúncio de imobiliária / profissional (só entram particulares)",
    "sem_telefone": "Anúncio sem telefone",
}


REL_DATE = re.compile(r"\b(hace|ha|faz|há)\s+(\d+|un|una|uma|um)\s+(minutos?|min|horas?|h|d[ií]as?|semanas?|meses|mes)\b"
                      r"|\b(\d+)\s+(minutes?|hours?|days?|weeks?)\s+ago\b|\b(hoy|ayer|hoje|ontem|today|yesterday)\b", re.I)
ABS_DATE = re.compile(r"\b\d{1,2} de [a-zçé]{3,10}( de \d{4})?( (às|a las|at|as) \d{1,2}:\d{2})?", re.I)
SHORT_DATE = re.compile(r"(?<![\w:])(\d{1,2})\s?(min|h|d|sem)\b", re.I)


def date_from_text(text, header=None):
    """Data escrita no post: 'Hace 28 horas', 'há 1 hora', '4 de dezembro de 2026 às 10:57', ou '1 h' no cabeçalho."""
    for src in (header or "", text or ""):
        m = ABS_DATE.search(src) or REL_DATE.search(src)
        if m:
            return m.group(0)
    m = SHORT_DATE.search(header or "")
    return m.group(0) if m else None


def has_direct_link(item):
    if item.get("platform") == "whatsapp":
        return True  # grupos de WhatsApp não têm link por mensagem; vale o telefone do autor
    url = (item.get("url") or "").strip()
    if not url or url == (item.get("_page") or "").strip():
        return False
    if "facebook.com" in url:
        # link do post, ou o link da pessoa dentro do grupo (mostra os posts dela no grupo)
        if re.search(r"/(posts|permalink)/|story_fbid=|/permalink\.php|/groups/[^/]+/user/\d+", url):
            return True
        # perfil ou página de quem publicou (serve como contato); a página do GRUPO ou a busca não servem
        path = re.sub(r"^https?://[^/]+", "", url).split("?")[0].rstrip("/")
        return bool(path) and not re.match(r"^/(groups/[^/]+|search.*|watch.*|marketplace.*|photo.*)$", path)
    if re.search(r"[?&](s|q|keywords)=|/app/search|/anuncios-en-", url):
        return False  # página de busca/categoria, não é o anúncio
    return True


class Context:
    """Configurações carregadas uma vez por execução."""

    def __init__(self, source=None, phase=None, module=None):
        s = db.all_settings()
        self.s = s
        self.source = source or {}
        self.module = module or self.source.get("module") or "servicos"
        self.phase = phase or s.get("phase", "carga_inicial")
        self.cats, self.locs = classifier._load_taxonomy()
        if self.module == "home":
            self.home_area = s.get("home_area") or None
        self.min_date = self._min_date()
        self.rejected = db.query("SELECT id, text FROM feedback WHERE label='ruim' ORDER BY id DESC LIMIT 500")

    def _min_date(self):
        if self.module == "home":
            return start_of_day_utc(int(self.s.get("home_days", 7)) - 1)
        hist = int(self.s.get("historical_search_days") or 0)
        if hist > 0:
            return start_of_day_utc(hist - 1)
        last = self.source.get("last_success_at")
        # cada fonte faz a sua própria carga inicial (hoje, ontem, anteontem) até a 1ª coleta com sucesso
        if self.phase == "carga_inicial" or (self.source and not last):
            return start_of_day_utc(int(self.s.get("initial_days", 3)) - 1)
        today = start_of_day_utc(0)
        if last:
            since = datetime.fromisoformat(last) - timedelta(minutes=int(self.s.get("overlap_minutes", 90)))
            return min(today, since)
        return today


def _discard(ctx, item, reason, detail=None, duplicate_of=None):
    db.insert("discards", {
        "source_id": ctx.source.get("id"), "platform": item.get("platform"), "url": item.get("url"),
        "title": (item.get("title") or "")[:300], "excerpt": (item.get("text") or "")[:600],
        "reason": reason, "detail": detail, "duplicate_of": duplicate_of, "at": db.now_iso()})
    return "descartada", reason


def _history(opp_id, event, detail=None):
    db.insert("opportunity_history", {"opportunity_id": opp_id, "at": db.now_iso(), "event": event,
                                      "detail": detail})


def score(c, published_iso, certainty, item):
    w = db.get_setting("score_weights", {})
    fr = freshness(published_iso, certainty)
    parts = {
        "intencao": round(w.get("intencao", 30) * c["intent_conf"]),
        "atualidade": {"hoje": 1, "ontem": .7, "2_dias": .45, "desconhecida": .2}.get(fr, 0) * w.get("atualidade", 25),
        "localizacao": w.get("localizacao", 20) if c["location_name"] else 0,
        "contato": w.get("contato", 10) if (c["phones"] or item.get("author_url")) else 0,
        "detalhe": w.get("detalhe", 10) * min(1, len(normalize(item.get("text") or "").split()) / 40),
        "categoria": w.get("categoria", 5) * c["class_conf"],
    }
    parts = {k: round(v) for k, v in parts.items()}
    return min(100, sum(parts.values())), parts


def find_existing(item, canon):
    if item.get("platform_id"):
        r = db.one("SELECT opportunity_id FROM opportunity_sources WHERE platform=? AND platform_id=?",
                   (item.get("platform"), str(item["platform_id"])))
        if r:
            return r["opportunity_id"], "id_da_plataforma"
    # mesmo texto da mesma pessoa já gravado = o mesmo post relido (não é novo, não é descarte)
    th = text_hash(f"{item.get('title') or ''}\n{item.get('text') or ''}".strip())
    if th:
        r = db.one("SELECT o.id FROM opportunities o JOIN opportunity_sources os ON os.opportunity_id=o.id "
                   "WHERE o.text_hash=? AND os.url=? LIMIT 1", (th, item.get("url") or ""))
        if r:
            return r["id"], "relido"
        r = db.one("SELECT id FROM discards WHERE url=? AND excerpt=? LIMIT 1",
                   (item.get("url") or "", (item.get("text") or "")[:600]))
        if r:
            return -1, "ja_descartado"
    if canon and item.get("platform") != "whatsapp" and not re.search(r"/groups/[^/]+/user/\d+", canon):  # link da pessoa ≠ link do post
        r = db.one("SELECT opportunity_id FROM opportunity_sources WHERE canonical_url=?", (canon,))
        if r:
            return r["opportunity_id"], "url_canonica"
    return None, None


def find_duplicate(ctx, item, c, thash, phone):
    """Procura a mesma necessidade já registrada (republicação, cópia em outro grupo/fonte)."""
    window = (datetime.now(timezone.utc) - timedelta(days=int(ctx.s.get("dedup_window_days", 10)))).isoformat()
    thr = float(ctx.s.get("dedup_similarity", 0.72))
    thr_author = float(ctx.s.get("dedup_similarity_same_author", 0.35))
    author = (item.get("author_name") or "").strip().lower()
    text = f"{item.get('title') or ''} {item.get('text') or ''}"

    # 1) texto idêntico normalizado
    if thash:
        r = db.one("SELECT id, author_name, phone FROM opportunities WHERE text_hash=? AND discovered_at>=?",
                   (thash, window))
        if r:
            ra = (r["author_name"] or "").strip().lower()
            if not author or not ra or ra == author or (phone and phone == r["phone"]) or len(normalize(text)) > 80:
                return r["id"], "texto_identico"
    # 2) candidatos: mesma categoria / mesmo telefone na janela
    cands = db.query(
        "SELECT id, title, text, author_name, phone, location_name FROM opportunities "
        "WHERE discovered_at>=? AND (category_slug=? OR (phone IS NOT NULL AND phone=?)) "
        "ORDER BY discovered_at DESC LIMIT 400", (window, c["category_slug"], phone or "-"))
    for o in cands:
        sim = similarity(text, f"{o['title'] or ''} {o['text'] or ''}")
        same_author = author and (o["author_name"] or "").strip().lower() == author
        same_phone = phone and phone == o["phone"]
        diff_author = author and o["author_name"] and not same_author
        if (same_author or same_phone) and sim >= thr_author:
            return o["id"], f"mesmo_{'autor' if same_author else 'telefone'}_sim_{sim}"
        if sim >= thr and not (diff_author and not same_phone and sim < 0.9):
            return o["id"], f"similaridade_{sim}"
        if ctx.s.get("dedup_use_ai") and 0.45 <= sim < thr and not diff_author:
            if classifier.same_need_ai(text, f"{o['title'] or ''} {o['text'] or ''}"):
                return o["id"], f"ia_semantica_sim_{sim}"
    return None, None


def _fill_missing(opp_id, item):
    """Anúncio já salvo sem telefone/link do anúncio: completa com o que veio agora (portais com 'Ver teléfono')."""
    from .textutil import extract_phones
    o = db.one("SELECT phone, url, text FROM opportunities WHERE id=?", (opp_id,))
    if not o:
        return False
    upd = {}
    ph = extract_phones(item.get("text") or "")
    if ph and not o["phone"]:
        upd["phone"] = ph[0]
    new_url = item.get("url") or ""
    if new_url and ("/inmueble/" in new_url or "/d?" in new_url or new_url.endswith("/d")) and "/inmueble/" not in (o["url"] or ""):
        upd["url"] = new_url
    if len(item.get("text") or "") > len(o["text"] or ""):
        upd["text"] = item["text"]
    if upd:
        upd["updated_at"] = db.now_iso()
        db.update("opportunities", opp_id, upd)
    return bool(upd)


def merge_into(opp_id, ctx, item, canon, reason):
    _fill_missing(opp_id, item)
    db.insert("opportunity_sources", {
        "opportunity_id": opp_id, "source_id": ctx.source.get("id"), "platform": item.get("platform"),
        "platform_id": str(item.get("platform_id") or "") or None, "url": item.get("url"),
        "canonical_url": canon, "author_name": item.get("author_name"), "discovered_at": db.now_iso()})
    db.execute("UPDATE opportunities SET duplicates_count=duplicates_count+1, updated_at=? WHERE id=?",
               (db.now_iso(), opp_id))
    _history(opp_id, "nova_fonte", f"{item.get('platform')} — {item.get('url')} ({reason})")
    _discard(ctx, item, "duplicada", reason, duplicate_of=opp_id)
    return "fundida", opp_id


def process(ctx, item):
    """item: dict com platform, platform_id, url, title, text, author_name, author_url,
    published (str/epoch/datetime), location_hint, group_name."""
    title, text = (item.get("title") or "").strip(), (item.get("text") or "").strip()
    full = f"{title}\n{text}".strip()
    if len(normalize(full)) < 15:
        return _discard(ctx, item, "sem_informacao")
    if not has_direct_link(item):
        return _discard(ctx, item, "sem_link_direto", item.get("url"))
    canon = canonical_url(item.get("url"))

    # já conhecida (mesmo post recapturado) → só atualiza se mudou
    existing, how = find_existing(item, canon)
    if existing == -1:
        return "conhecida", None
    if existing and ctx.module == "home" and item.get("images"):
        o_img = db.one("SELECT images FROM opportunities WHERE id=?", (existing,))
        if o_img is not None and not db.jload(o_img.get("images"), []):
            from .media import save_images
            save_images(existing, item["images"])
    if existing:
        o = db.one("SELECT text FROM opportunities WHERE id=?", (existing,))
        if o and normalize(o["text"]) != normalize(text) and len(text) > len(o["text"] or ""):
            db.update("opportunities", existing, {"text": text, "text_norm": normalize(full),
                                                  "text_hash": text_hash(full), "updated_at": db.now_iso()})
            _history(existing, "atualizada", "Texto alterado na fonte")
            return "atualizada", existing
        if _fill_missing(existing, item):
            return "atualizada", existing
        return "conhecida", existing

    # data original
    portal = ctx.module == "home" and item.get("platform") not in ("facebook", "whatsapp")
    # nos portais, data só a do próprio card ("hace 3 horas"); nunca a do texto ("disponible desde el 1 de enero")
    raw_date = item.get("published") or (None if portal else date_from_text(full, item.get("header")))
    if raw_date and not item.get("published"):
        item["published"] = raw_date
    pub_dt, cert = parse_date(raw_date)
    pub_iso = to_utc_iso(pub_dt)
    if cert == DESCONHECIDA:
        allow = ctx.s.get("accept_unknown_dates", False)
        if ctx.module == "home" and item.get("platform") not in ("facebook", "whatsapp"):
            allow = ctx.s.get("home_accept_unknown_dates", True)  # portais: lista ordenada por data, só o topo
        if not allow:
            return _discard(ctx, item, "data_desconhecida")
    elif pub_dt < ctx.min_date:
        return _discard(ctx, item, "antiga", f"publicada em {pub_iso}; mínimo {to_utc_iso(ctx.min_date)}")

    # classificação
    if ctx.module == "home":
        from .home import classify_home
        c = classify_home(title, text, ctx.locs, ctx.home_area, hint=item.get("city_hint") or item.get("location_hint"),
                          seller=item.get("seller"), strict_city=bool(item.get("city_strict")), page=item.get("_page"))
        if c["intent"] != "aluga":
            return _discard(ctx, item, c["intent"] if c["intent"] in DISCARD_REASONS else "indefinido")
        if not c["category_slug"]:
            return _discard(ctx, item, "fora_das_categorias")
        if not c["in_area"]:
            return _discard(ctx, item, "fora_da_area", c["location_name"])
        if c["agency"] and ctx.s.get("home_only_private", True):
            return _discard(ctx, item, "imobiliaria", item.get("seller") or "texto de imobiliária")
        if item.get("phone"):
            from .textutil import extract_phones
            c["phones"] = list(dict.fromkeys(extract_phones(item["phone"]) + c["phones"]))
        if not c["phones"] and item.get("author_name"):
            from .textutil import extract_phones
            c["phones"] = extract_phones(item["author_name"])
        if not c["phones"] and ctx.s.get("home_require_phone", False):
            if not ctx.s.get("home_third_party", True) or not item.get("url"):
                return _discard(ctx, item, "sem_telefone")
            item["_third_party"] = True   # sem telefone: entra em "Anuncios de terceros", com o link do anúncio
        c["intent"] = "aluga"
    else:
        c = classifier.classify(title, text + (" " + item["location_hint"] if item.get("location_hint") else ""),
                                ctx.cats, ctx.locs)
    if not c["category_slug"]:
        return _discard(ctx, item, "fora_das_categorias")
    per_cat = (ctx.s.get("category_intents") or {}).get(c["category_slug"])
    accepted = per_cat or ctx.s.get("accepted_intents", ["procura_profissional", "pedido_orcamento"])
    if ctx.module == "home":
        accepted = ["aluga"]
    if c["intent"] not in accepted:
        return _discard(ctx, item, c["intent"] if c["intent"] in DISCARD_REASONS else "indefinido",
                        f"intenção={c['intent']} ({c['intent_conf']})")
    if c["intent"] != "indefinido" and c["intent_conf"] < float(ctx.s.get("min_intent_confidence", 0.45)):
        return _discard(ctx, item, "baixa_confianca", f"{c['intent_conf']}")

    # aprendizado: compara com exemplos que o usuário rejeitou
    for fb in ctx.rejected:
        sim = learned_similarity(fb["text"], full)
        if sim >= float(ctx.s.get("feedback_similarity", 0.6)):
            return _discard(ctx, item, "parecido_com_rejeitado", f"sim={sim} com exemplo #{fb['id']}")
    if not c["phones"] and item.get("author_name"):  # WhatsApp: o autor costuma ser o próprio número
        from .textutil import extract_phones
        c["phones"] = extract_phones(item["author_name"])
    phone = c["phones"][0] if (c["phones"] and ctx.s.get("store_phones", True)) else None
    thash = text_hash(full)
    dup, why = find_duplicate(ctx, item, c, thash, phone)
    if dup:
        return merge_into(dup, ctx, item, canon, why)

    sc, detail = score(c, pub_iso, cert, item)
    detail["termos"] = c["matched_terms"][:8]
    if c.get("ai_reason"):
        detail["ia"] = c["ai_reason"]
    cat_name = next((x["name"] for x in ctx.cats if x["slug"] == (c["subcategory_slug"] or c["category_slug"])), None)
    if ctx.module == "home":
        from .home import CATEGORIES as HC
        cat_name = dict(HC).get(c["category_slug"])
    oid = db.insert("opportunities", {
        "category_slug": c["category_slug"], "subcategory_slug": c["subcategory_slug"], "service_label": cat_name,
        "intent": c["intent"], "intent_conf": c["intent_conf"], "urgency": c["urgency"],
        "title": title[:300], "text": text, "text_norm": normalize(full), "text_hash": thash,
        "author_name": item.get("author_name"), "author_url": item.get("author_url"), "phone": phone,
        "platform": item.get("platform"), "platform_id": str(item.get("platform_id") or "") or None,
        "url": item.get("url"), "canonical_url": canon,
        "location_name": c["location_name"] or item.get("location_hint"),
        "published_at": pub_iso, "published_raw": str(item.get("published") or "")[:80],
        "date_certainty": cert, "discovered_at": db.now_iso(), "updated_at": db.now_iso(),
        "score": sc, "score_detail": detail, "class_conf": c["class_conf"], "class_method": c["class_method"],
        "language": c["language"], "status": "nova", "seen": 0, "duplicates_count": 0,
        "source_id": ctx.source.get("id"), "module": ctx.module, "price": c.get("price"), "rooms": c.get("rooms"),
        "rental_term": c.get("term"), "source_label": (item.get("group_name") or "")[:150] or None,
        **({"third_party": 1 if item.get("_third_party") else 0} if ctx.module == "home" else {})})
    if ctx.module == "home" and item.get("images"):
        from .media import save_images
        save_images(oid, item["images"])
    db.insert("opportunity_sources", {
        "opportunity_id": oid, "source_id": ctx.source.get("id"), "platform": item.get("platform"),
        "platform_id": str(item.get("platform_id") or "") or None, "url": item.get("url"),
        "canonical_url": canon, "author_name": item.get("author_name"), "discovered_at": db.now_iso()})
    _history(oid, "descoberta", f"{item.get('platform')} {item.get('group_name') or ''}".strip())
    return "nova", oid
