"""Classificação das publicações.
Duas camadas: (1) regras multilíngues ES/PT/EN sempre ativas, transparentes e grátis;
(2) IA (OpenAI/Anthropic/compatível) opcional, que interpreta o contexto quando há chave configurada.
A IA nunca inventa dados: só pode escolher entre categorias/intenções existentes."""
import json
import re

import requests

from . import config, db
from .textutil import contains_term, extract_phones, normalize

INTENTS = {
    "procura_profissional": "Pessoa procurando profissional",
    "pedido_orcamento": "Pedido de orçamento",
    "oferece_servico": "Profissional oferecendo serviço",
    "empresa_anuncia": "Empresa anunciando serviço",
    "conversa": "Apenas conversa sobre o assunto",
    "publicidade": "Publicidade / spam",
    "contratacao_realizada": "Contratação já realizada",
    "indefinido": "Indefinido",
}

P_SEEK = [  # procura (peso)
    (r"\b(busco|buscamos|buscando|se busca|se buscan?|necesito|necesitamos|se necesita|se necesitan?|"
     r"precis[oa] de|precisamos|procuro|procuramos|estou procurando|to procurando|"
     r"looking for|i need|we need|need a|need someone|seeking|wanted)\b", 3),
    (r"\b(alguien (que|para|sabe|conoce|me recomienda|de confianza)|alguem (que|para|conhece|indica)|"
     r"anyone (know|recommend|available)|can anyone|someone to|alguna persona|alguna chica|alguna señora|alguna senora)\b", 2.5),
    (r"\b(recomendad|recomendaci|me recomiendan|recomiendan|recomendam|indicacao|indicacoes|me indicam|"
     r"recommendation|recommend a|conoceis a|conoceis alguien|sabeis de)\b", 2),
    (r"\b(urgente|urge|para mañana|para manana|lo antes posible|asap|esta semana|hoy mismo|pra amanha|para amanha)\b", 1),
    (r"\b(interesad[oa]s? (mandar|enviar) (mp|privado)|mandar privado|por privado|manda mensagem|dm me|me escriban)\b", 0.8),
]
# profissional procurando trabalho / se anunciando — nunca é cliente
P_JOBSEEKER = (r"\b(busco trabajo|busco empleo|estoy buscando trabajo|buscando trabajo|busco trabajo de|me ofrezco|"
               r"ofrezco mis servicios|ofrezco servicio|soy (una )?(chica|senora|mujer|persona|limpiadora|cuidadora|ninera|canguro|"
               r"pintor|electricista|fontanero|albanil|jardinero|manitas|interna|externa)|tengo experiencia como|"
               r"procuro trabalho|procuro emprego|estou procurando trabalho|me ofereco|sou (diarista|baba|cuidadora|faxineira)|"
               r"looking for work|looking for a job|i am a cleaner|i am a nanny)\b")
# fala com o leitor ("¿Buscas a alguien...? ¿Necesitas...?") = anúncio de profissional
P_ADDRESS = (r"\b(buscas|necesitas|precisas|necesita usted|busca usted|buscan|necesitan|voce precisa|precisa de alguem|"
             r"do you need|are you looking for)\b")
P_RATE = r"\d+ ?(€|eur|euros)? ?(/|la|por|a la|p) ?(h|hora|horas)\b|\b\d+ ?€"
# venda de produto / máquina / veículo (preço em destaque, sem pedido de serviço)
P_SALE = (r"\b(vendo|se vende|vende|a la venta|en venta|precio|oferta|ocasion|seminuevo|segunda mano|nuevo a estrenar|"
          r"envio disponible|envio gratis|negociable|no negociable|kms|cv|modelo|marca|garantia|estrenar|"
          r"retroexcavadora|excavadora|maquina|maquinaria|motor|cilindro|toneladas|remolque)\b")
P_PRICE = r"\d[\d.,]*\s?(€|eur\b|euros\b)"
# quem CONTRATA (vaga / pedido): ganha de "con experiencia", "responsable", etc.
P_EMPLOYER = (r"\b(se busca|se buscan|se necesita|se necesitan|buscamos|necesitamos|precisamos|se requiere|se solicita|"
              r"se precisa|estamos buscando|ofrecemos (contrato|sueldo|salario|alta)|interesad[oa]s (enviar|mandar|llamar|escribir)|"
              r"enviar curriculum|mandar cv|enviar cv|incorporacion inmediata|we are looking for|we need|hiring|"
              r"pagamos|se paga|pago (de|por)|sueldo de|salario de|remuneracion|ofrecemos|alta en la seguridad social|"
              r"con contrato|contrato de trabajo|horario de)\b")
P_QUOTE = r"\b(presupuesto|presupuestos|orcamento|orcamentos|quote|quotes|cuanto cobra|cuanto costaria|cuanto me cobrarian|quanto custa|quanto cobra|how much)\b"
P_OFFER = [
    (r"\b(me ofrezco|ofrezco|se ofrece|nos ofrecemos|ofrecemos|disponible para|disponibilidad para|"
     r"ofereco|me ofereco|estou disponivel|faco (faxina|limpeza|servic)|realizo|realizamos|hago (limpiezas|trabajos|reformas)|"
     r"i offer|we offer|available for|i am a|i'm a|soy (limpiadora|cuidadora|niñera|pintor|electricista|fontanero|jardinero)|"
     r"alquilo|se alquila|alquila mi|alugo|aluga-se|for rent|rento mi|cedo mi cuenta|ofrezco cuenta|"
     r"tengo experiencia|tengo mucha experiencia|cuento con experiencia|busco trabajo|busco empleo|procuro trabalho|looking for work|looking for a job)\b", 3),
]
P_BUSINESS = r"\b(empresa de|somos una empresa|somos especialistas|presupuesto sin compromiso|sin compromiso|llamenos|llamanos|contactenos|visite|visita nuestra web|www\.|\.com\b|profesionales cualificados|garantia|financiacion|whatsapp \d|tlf|telefono de contacto)\b"
P_ADS = r"\b(oferta|descuento|promocion|promo|\d+ ?% ?(dto|off|descuento)|sorteo|gana|gratis|click|haz clic|link in bio)\b"
P_DONE = r"\b(ya (encontr|tengo|esta cubierto|lo tengo)|cubierto|encontrado|gracias a todos ya|ja (encontrei|consegui)|ja temos|resolvido|found someone|already found|no longer needed|closed)\b"
P_URGENT = r"\b(urgente|urge|hoy|para mañana|manana|lo antes posible|asap|ya mismo|hoje|amanha|today|tomorrow|esta semana|this week)\b"

LANG_WORDS = {
    "es": {"el", "la", "los", "las", "para", "que", "busco", "necesito", "una", "por", "con", "mi", "de", "en", "y", "piso"},
    "pt": {"o", "a", "os", "as", "para", "que", "preciso", "uma", "um", "com", "minha", "meu", "de", "em", "e", "voce", "nao"},
    "en": {"the", "a", "for", "to", "and", "need", "my", "with", "someone", "in", "of", "looking", "i", "we"},
}


def detect_language(norm):
    words = norm.split()
    scores = {lang: sum(1 for w in words if w in vocab) for lang, vocab in LANG_WORDS.items()}
    # palavras exclusivas desempatam
    if re.search(r"\b(nao|voce|preciso|tambem|obrigad)\b", norm):
        scores["pt"] += 3
    if re.search(r"\b(necesito|tambien|gracias|piso|ninos)\b", norm):
        scores["es"] += 3
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "desconhecido"


def _load_taxonomy():
    cats = db.query("SELECT * FROM categories WHERE active=1 AND COALESCE(module,'servicos')='servicos'")
    locs = db.query("SELECT * FROM locations WHERE active=1")
    for c in cats:
        c["keywords"] = db.jload(c["keywords"], [])
        c["phrases"] = db.jload(c["phrases"], [])
        c["negative"] = db.jload(c["negative"], [])
    for l in locs:
        l["aliases"] = db.jload(l["aliases"], [])
    return cats, locs


def match_category(norm, cats):
    """Retorna (categoria_pai, subcategoria, força, termos)."""
    scores = {}
    hits = {}
    for c in cats:
        s = 0
        found = []
        for kw in c["keywords"]:
            if contains_term(norm, kw):
                s += 2 if " " in kw.strip() else 1
                found.append(kw)
        for ph in c["phrases"]:
            if contains_term(norm, ph):
                s += 3
                found.append(ph)
        for ng in c["negative"]:
            if contains_term(norm, ng):
                s -= 2
        if s > 0:
            scores[c["slug"]] = s
            hits[c["slug"]] = found
    if not scores:
        return None, None, 0, []
    bycat = {c["slug"]: c for c in cats}
    # soma o peso das subcategorias no pai
    parent_score = {}
    for slug, s in scores.items():
        p = bycat[slug]["parent_slug"] or slug
        parent_score[p] = parent_score.get(p, 0) + s
    parent = max(parent_score, key=lambda p: (parent_score[p], bycat.get(p, {}).get("priority", 5)))
    subs = {s: v for s, v in scores.items() if bycat[s]["parent_slug"] == parent}
    sub = max(subs, key=subs.get) if subs else None
    terms = sorted({t for s in scores for t in hits[s] if (bycat[s]["parent_slug"] or s) == parent})
    return parent, sub, parent_score[parent], terms


def match_location(norm, locs):
    best = None
    for l in locs:
        for alias in [l["name"]] + l["aliases"]:
            if contains_term(norm, alias):
                rank = (2 if l["kind"] == "bairro" else 1 if l["kind"] == "municipio" else 0, len(alias))
                if not best or rank > best[0]:
                    best = (rank, l)
    return best[1]["name"] if best else None


def detect_intent(norm, raw_text=""):
    seek = sum(w for p, w in P_SEEK if re.search(p, norm))
    offer = sum(w for p, w in P_OFFER if re.search(p, norm))
    business = 2 if re.search(P_BUSINESS, (raw_text or "").lower()) or re.search(P_BUSINESS, norm) else 0
    ads = 1.5 if re.search(P_ADS, norm) else 0
    done = re.search(P_DONE, norm) is not None
    quote = re.search(P_QUOTE, norm) is not None
    if done:
        return "contratacao_realizada", 0.75
    if re.search(P_PRICE, (raw_text or "").lower()) and re.search(P_SALE, norm) and seek < 3:
        return "publicidade", 0.85
    if re.search(P_JOBSEEKER, norm):
        return ("empresa_anuncia" if business else "oferece_servico"), 0.9
    if re.search(P_EMPLOYER, norm):
        return "procura_profissional", 0.85
    if re.search(P_ADDRESS, norm) and not re.search(r"\b(se busca|se necesita|necesito|busco a|buscamos)\b", norm):
        return ("empresa_anuncia" if business else "oferece_servico"), 0.8
    first_person = re.search(r"\b(cobro|mi precio|mis precios|mi tarifa|mis servicios|precio por hora|economico|economica|"
                             r"presupuesto gratis|cobro por hora)\b", norm)
    if re.search(P_RATE, raw_text.lower()) and seek < 3 and first_person:
        return "oferece_servico", 0.6
    if offer >= 3 and offer >= seek:
        return ("empresa_anuncia" if business else "oferece_servico"), min(0.95, 0.55 + offer * 0.1)
    if business and seek < 2:
        return "empresa_anuncia", 0.7
    if ads >= 1.5 and seek < 2:
        return "publicidade", 0.6
    if seek >= 2:
        conf = min(0.97, 0.5 + seek * 0.08 - offer * 0.1)
        return ("pedido_orcamento" if quote and seek < 3 else "procura_profissional"), round(conf, 2)
    if quote:
        return "pedido_orcamento", 0.55
    if "?" in raw_text and seek > 0:
        return "procura_profissional", 0.5
    if "?" in raw_text:
        return "conversa", 0.45
    return "indefinido", 0.2


def classify_rules(title, text, cats=None, locs=None):
    if cats is None:
        cats, locs = _load_taxonomy()
    full = f"{title or ''}\n{text or ''}"
    norm = normalize(full)
    cat, sub, strength, terms = match_category(norm, cats)
    intent, iconf = detect_intent(norm, full)
    loc = match_location(norm, locs)
    urgency = "alta" if re.search(P_URGENT, norm) else None
    # vaga curta: "Operario de Fábrica Alimentaria 13€/H +34 666..." = alguém oferecendo trabalho
    if cat and intent in ("indefinido", "conversa") and (re.search(P_RATE, full.lower()) or extract_phones(full)) \
            and not re.search(P_JOBSEEKER, norm):
        intent, iconf = "procura_profissional", 0.6
    cconf = 0.0 if not cat else min(0.95, 0.35 + strength * 0.12)
    return {
        "category_slug": cat, "subcategory_slug": sub, "matched_terms": terms,
        "intent": intent, "intent_conf": iconf, "urgency": urgency,
        "location_name": loc, "language": detect_language(norm),
        "class_conf": round(cconf, 2), "class_method": "regras",
        "phones": extract_phones(full),
    }


# ------------------------------------------------------------------ IA opcional
AI_PROMPT = """Você classifica publicações para uma plataforma que encontra pessoas que querem CONTRATAR serviços.
Responda SOMENTE um JSON com as chaves:
category (uma de: {cats} ou null), subcategory (uma de: {subs} ou null),
intent (uma de: {intents}), intent_conf (0-1), urgency ("alta"|"normal"|null),
location (cidade/bairro mencionado no texto ou null — não invente), language ("es"|"pt"|"en"|outro),
reason (curta, em português).
Regras: reconheça pedidos implícitos (ex.: "deixar o apartamento pronto para os hóspedes" = limpeza turística;
"senhora de confiança para ficar com minha mãe" = cuidados com idosos). Diferencie quem procura de quem oferece.
Publicação:
\"\"\"{text}\"\"\""""


def ai_enabled():
    mode = db.get_setting("ai_classification", "auto")
    return mode != "regras" and bool(config.AI_API_KEY and config.AI_PROVIDER)


def classify_ai(title, text, cats):
    parents = [c["slug"] for c in cats if not c["parent_slug"]]
    subs = [c["slug"] for c in cats if c["parent_slug"]]
    prompt = AI_PROMPT.format(cats=", ".join(parents), subs=", ".join(subs),
                              intents=", ".join(INTENTS), text=f"{title or ''}\n{text or ''}"[:3000])
    if config.AI_PROVIDER == "anthropic":
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=40, headers={
            "x-api-key": config.AI_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": config.AI_MODEL or "claude-haiku-5-5", "max_tokens": 400,
                  "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        out = r.json()["content"][0]["text"]
    else:
        base = config.AI_BASE_URL or "https://api.openai.com/v1"
        r = requests.post(f"{base}/chat/completions", timeout=40,
                          headers={"Authorization": f"Bearer {config.AI_API_KEY}"},
                          json={"model": config.AI_MODEL or "gpt-4o-mini", "temperature": 0,
                                "response_format": {"type": "json_object"},
                                "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        out = r.json()["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", out, re.S)
    data = json.loads(m.group(0)) if m else {}
    if data.get("category") not in parents:
        data["category"] = None
    if data.get("subcategory") not in subs:
        data["subcategory"] = None
    if data.get("intent") not in INTENTS:
        data["intent"] = "indefinido"
    return data


def classify(title, text, cats=None, locs=None):
    if cats is None:
        cats, locs = _load_taxonomy()
    res = classify_rules(title, text, cats, locs)
    mode = db.get_setting("ai_classification", "auto")
    # Usa IA quando configurada; em "auto" só gasta IA quando as regras ficam em dúvida
    doubtful = res["intent"] in ("indefinido", "conversa") or res["class_conf"] < 0.5 or res["intent_conf"] < 0.6
    if ai_enabled() and (mode == "ia" or doubtful):
        try:
            ai = classify_ai(title, text, cats)
            res.update({
                "category_slug": ai.get("category") or res["category_slug"],
                "subcategory_slug": ai.get("subcategory") or res["subcategory_slug"],
                "intent": ai.get("intent", res["intent"]),
                "intent_conf": float(ai.get("intent_conf") or res["intent_conf"]),
                "urgency": "alta" if ai.get("urgency") == "alta" else res["urgency"],
                "location_name": res["location_name"] or ai.get("location"),
                "language": ai.get("language") or res["language"],
                "class_conf": max(res["class_conf"], 0.7 if ai.get("category") else 0),
                "class_method": "regras+ia", "ai_reason": ai.get("reason"),
            })
        except Exception as e:  # IA fora do ar não para o motor
            db.log("warn", "ia", "Falha na classificação por IA; usando regras", str(e)[:300])
    return res


def same_need_ai(text_a, text_b):
    """Comparação semântica opcional para dedup em casos limítrofes."""
    if not ai_enabled():
        return None
    prompt = ("As duas publicações abaixo descrevem a MESMA necessidade da MESMA pessoa (republicação/cópia)? "
              "Responda só JSON {\"same\": true|false}.\nA: " + text_a[:1500] + "\nB: " + text_b[:1500])
    try:
        if config.AI_PROVIDER == "anthropic":
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=30, headers={
                "x-api-key": config.AI_API_KEY, "anthropic-version": "2023-06-01"},
                json={"model": config.AI_MODEL or "claude-haiku-5-5", "max_tokens": 50,
                      "messages": [{"role": "user", "content": prompt}]})
            out = r.json()["content"][0]["text"]
        else:
            base = config.AI_BASE_URL or "https://api.openai.com/v1"
            r = requests.post(f"{base}/chat/completions", timeout=30,
                              headers={"Authorization": f"Bearer {config.AI_API_KEY}"},
                              json={"model": config.AI_MODEL or "gpt-4o-mini", "temperature": 0,
                                    "messages": [{"role": "user", "content": prompt}]})
            out = r.json()["choices"][0]["message"]["content"]
        return re.search(r'"same"\s*:\s*true', out) is not None
    except Exception:
        return None
