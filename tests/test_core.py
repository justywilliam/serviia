from datetime import datetime, timedelta

from app import db
from app.classifier import classify_rules
from app.dates import TZ, freshness, parse_date, to_utc_iso
from app.engine import ingest
from app.textutil import canonical_url, extract_phones, similarity

NOW = datetime(2026, 12, 4, 10, 0, tzinfo=TZ)


# ------------------------------------------------------------- datas / atualidade
def test_dates_relative_and_absolute():
    d, c = parse_date("hace 2 horas", NOW)
    assert c == "aproximada" and d.astimezone(TZ).hour == 8
    d, c = parse_date("5 min", NOW)
    assert c == "exata"
    d, c = parse_date("ayer a las 18:30", NOW)
    assert d.astimezone(TZ).day == 3 and d.astimezone(TZ).hour == 18 and c == "exata"
    d, c = parse_date("ontem", NOW)
    assert d.astimezone(TZ).day == 3 and c == "aproximada"
    d, c = parse_date("2 days ago", NOW)
    assert d.astimezone(TZ).day == 2
    d, c = parse_date("3 de diciembre", NOW)
    assert d.astimezone(TZ).month == 12 and d.astimezone(TZ).day == 3
    d, c = parse_date("2026-12-04T07:15:00Z", NOW)
    assert c == "exata"
    assert parse_date("", NOW) == (None, "desconhecida")
    assert parse_date("blabla", NOW) == (None, "desconhecida")


def test_freshness_buckets():
    f = lambda days: freshness(to_utc_iso(NOW - timedelta(days=days)), "exata", NOW)
    assert (f(0), f(1), f(2), f(5)) == ("hoje", "ontem", "2_dias", "antiga")
    assert freshness(None, "desconhecida", NOW) == "desconhecida"


# ------------------------------------------------------------- texto
def test_canonical_and_phones():
    a = canonical_url("https://m.facebook.com/groups/123/permalink/456/?mibextid=abc&__cft__=x")
    b = canonical_url("https://www.facebook.com/groups/123/posts/456")
    assert a == b
    assert extract_phones("llamar al 612 34 56 78 o +34 699123456") == ["+34612345678", "+34699123456"]
    assert similarity("Busco limpiadora para piso en Alicante urgente", "busco limpiadora para piso en alicante!!") > 0.8


# ------------------------------------------------------------- classificação
def test_classify_implicit_and_languages():
    c = classify_rules("", "Alguien de confianza para dejar el piso listo para recibir a los huéspedes mañana en San Juan?")
    assert c["category_slug"] == "limpeza" and c["intent"] == "procura_profissional"
    assert c["location_name"] == "San Juan de Alicante"
    c = classify_rules("", "Alguém conhece uma senhora de confiança para ficar com a minha mãe durante a tarde? Moro em Elche")
    assert c["category_slug"] == "idosos" and c["intent"] == "procura_profissional" and c["language"] == "pt"
    c = classify_rules("", "Looking for a cleaner for my apartment in Benidorm, twice a week")
    assert c["category_slug"] == "limpeza" and c["intent"] == "procura_profissional" and c["language"] == "en"
    c = classify_rules("", "Me ofrezco como limpiadora por horas en Alicante, tengo experiencia")
    assert c["intent"] == "oferece_servico"
    c = classify_rules("", "Empresa de limpieza, presupuesto sin compromiso. Llámenos www.limpiezas.com")
    assert c["intent"] == "empresa_anuncia"
    c = classify_rules("", "Necesito presupuesto para reformar el baño en San Vicente")
    assert c["category_slug"] == "reformas" and c["intent"] in ("procura_profissional", "pedido_orcamento")
    c = classify_rules("", "Gracias a todos, ya encontré limpiadora")
    assert c["intent"] == "contratacao_realizada"


# ------------------------------------------------------------- pipeline + dedup
def item(text, url, author="Ana", when="hace 1 hora", pid=None):
    return {"platform": "facebook", "platform_id": pid, "url": url, "text": text, "author_name": author,
            "published": when}


def test_pipeline_dedup_and_discards(src):
    t = "Busco limpiadora para mi piso en Alicante, 3 horas a la semana. Interesadas mandar privado"
    st = ingest([
        item(t, "https://www.facebook.com/groups/1/posts/10"),
        item(t, "https://m.facebook.com/groups/1/permalink/10/?mibextid=x"),           # mesma URL -> conhecida
        item(t + " 🙏", "https://www.facebook.com/groups/2/posts/20"),                  # outro grupo -> fundida
        item("Busco limpiadora para mi piso en Alicante 3h semanales, mandar privado gracias",
             "https://www.facebook.com/groups/3/posts/30"),                              # mesmo autor, editado -> fundida
        item(t, "https://www.facebook.com/groups/4/posts/40", author="Pedro"),          # texto idêntico, outro autor
        item("Me ofrezco como limpiadora en Alicante, experiencia", "https://x/1"),     # oferta -> descarte
        item("Busco limpiadora en Alicante para el sábado", "https://x/2", when="hace 9 días"),  # antiga
        item("Vendo sofá de 3 plazas en Elche, buen estado precio 100 euros", "https://x/3"),     # fora categorias
    ], src)
    assert st["new"] == 1
    assert st["known"] == 1
    assert st["merged"] == 3
    reasons = {r["reason"] for r in db.query("SELECT reason FROM discards")}
    assert {"oferece_servico", "antiga", "fora_das_categorias", "duplicada"} <= reasons
    o = db.one("SELECT * FROM opportunities")
    assert o["duplicates_count"] == 3 and o["category_slug"] == "limpeza" and o["location_name"] == "Alicante"
    assert db.scalar("SELECT COUNT(*) AS n FROM opportunity_sources") == 4


def test_different_people_similar_need_are_separate(src):
    st = ingest([
        item("Necesito canguro para dos niños los martes por la tarde en Elche", "https://x/a", author="Laura"),
        item("Necesito canguro para mi bebé los fines de semana en Torrevieja", "https://x/b", author="Marta"),
    ], src)
    assert st["new"] == 2


def test_unknown_date_rejected_and_date_from_text(src):
    st = ingest([item("Busco jardinero para cortar el césped en El Campello", "https://x/j", when=None),
                 item("SE BUSCA LIMPIADORA Alicante, persona responsable. Hace 28 horas", "https://www.milanuncios.com/servicio-domestico/se-busca-limpiadora-1.htm", when=None, author="A"),
                 item("SE NECESITA CUIDADORA en Elche. Hace 20 días", "https://www.milanuncios.com/servicio-domestico/cuidadora-2.htm", when=None, author="B"),
                 item("Busco pintor para mi piso en Alicante", "https://www.milanuncios.com/anuncios-en-alicante/?s=busco%20pintor", author="C")], src)
    assert st["new"] == 1
    reasons = {r["reason"] for r in db.query("SELECT reason FROM discards")}
    assert {"data_desconhecida", "antiga", "sem_link_direto"} <= reasons


def test_initial_phase_accepts_three_days(src):
    db.set_setting("phase", "carga_inicial")
    st = ingest([item("Busco pintor para pintar piso en Alicante", "https://x/p", when="hace 2 días"),
                 item("Busco fontanero urgente en Alicante, fuga en la cocina", "https://x/f", when="hace 4 días")],
                src, phase="carga_inicial")
    assert st["new"] == 1


def test_connector_failure_is_isolated():
    from app.engine import run_source
    sid = db.insert("sources", {"name": "quebrada", "connector": "html_generic", "url": "x",
                                "config": {"urls": ["http://127.0.0.1:9/nada"]}, "active": 1,
                                "status": "funcionando", "created_at": db.now_iso()})
    for _ in range(3):
        r = run_source(sid)
        assert "error" in r
    s = db.one("SELECT * FROM sources WHERE id=?", (sid,))
    assert s["status"] == "com_falha" and s["consecutive_failures"] == 3


def test_more_language_cases():
    c = classify_rules("", "Preciso de alguém para cuidar do meu bebê às tardes em San Vicente. Alguém indica?")
    assert c["category_slug"] == "criancas" and c["intent"] == "procura_profissional" and c["language"] == "pt"
    c = classify_rules("", "Need a handyman to fix a leaking tap in Playa de San Juan this week")
    assert c["category_slug"] == "reformas" and c["urgency"] == "alta" and c["location_name"] == "Playa de San Juan"
    c = classify_rules("", "Necesito mudanza pequeña: llevar un sofá de Elche a Santa Pola el sábado")
    assert c["category_slug"] == "mudancas"


def test_each_source_has_own_initial_load(src):
    # fonte sem coleta anterior aceita até anteontem mesmo com o sistema em modo contínuo
    st = ingest([item("Busco pintor para pintar mi piso en Elche", "https://x/q", when="hace 2 días")], src, phase="continuo")
    assert st["new"] == 1
    db.update("sources", src["id"], {"last_success_at": db.now_iso()})
    s2 = db.one("SELECT * FROM sources WHERE id=?", (src["id"],))
    st = ingest([item("Busco electricista para cambiar enchufes en Elda", "https://x/r", when="hace 2 días")], s2, phase="continuo")
    assert st["new"] == 0


def test_professional_ads_are_not_clients():
    for t in ["¿Buscas a alguien que se ocupe de la limpieza? 12 € la hora en Alicante",
              "SOY CUIDADORA en Torrevieja. ¡BUSCO TRABAJO! ¿Necesitas a alguien para tu madre?",
              "Chica responsable busco trabajo de limpieza por horas en Elche"]:
        assert classify_rules("", t)["intent"] in ("oferece_servico", "empresa_anuncia"), t
    for t in ["SE BUSCA LIMPIADORA en Montebello, persona responsable", "Se necesita cuidador por turnos en Alicante",
              "Necesito canguro para el sábado en Elche, ¿alguien?"]:
        assert classify_rules("", t)["intent"] in ("procura_profissional", "pedido_orcamento"), t


def test_only_people_needing_a_service(src):
    st = ingest([item("Necesito niñera para mis dos hijos por las tardes en San Vicente, tel 699 111 222", "https://x/n"),
                 item("Se me ha roto el grifo de la cocina, alguien que me lo arregle en Elche?", "https://x/f", author="Luis"),
                 item("Alquilo cuenta de Glovo en Alicante, disponible ya", "https://x/g", author="Pepe"),
                 item("Mochila de reparto Glovo 35 euros, vendo", "https://x/m", author="Ana2"),
                 item("Busco trabajo de limpieza por horas en Alicante, tengo experiencia", "https://x/t", author="Rosa")], src)
    assert st["new"] == 2
    assert {r["category_slug"] for r in db.query("SELECT category_slug FROM opportunities")} == {"criancas", "reformas"}


def test_extension_tasks_order_and_rotation():
    from app.api import _ext_tasks
    fb = {"last_success_at": "2026-01-01T00:00:00+00:00"}
    groups = [{"id": i, "name": f"g{i}", "url": f"https://www.facebook.com/groups/{i}/", "region": r}
              for i, r in [(1, "Elche"), (2, "Alicante"), (3, "Santa Pola"), (4, "Alicante")]]
    groups.sort(key=lambda g: (0 if g["region"] == "Alicante" else 1, g["id"]))
    s = {"extension_groups_per_cycle": 3, "extension_scroll_rounds": 5}
    t = _ext_tasks(s, ["https://milanuncios/x"], groups, fb, advance=True)
    assert [x["type"] for x in t] == ["group", "group", "page", "group"]
    assert [x["region"] for x in t if x["type"] == "group"] == ["Alicante", "Alicante", "Elche"]
    assert "sorting_setting=CHRONOLOGICAL" in t[0]["open_url"]
    s["ext_group_cursor"] = db.get_setting("ext_group_cursor")
    t2 = _ext_tasks(s, [], groups, fb)
    assert t2[0]["name"] == "g3"


def test_sale_and_learning(src):
    assert classify_rules("", "MINI RETROEXCAVADORA 4.840 € Multiprovincia MINI EXCAVADORA BAIMSE BM10 MOTOR KOPP 1 CILINDRO jardin")["intent"] == "publicidade"
    st = ingest([item("Necesito alguien para desbrozar una parcela en Busot este fin de semana", "https://x/p1", author="A")], src)
    assert st["new"] == 1
    db.insert("feedback", {"label": "ruim", "text": "Necesito alguien para desbrozar una parcela en Busot este fin de semana", "at": db.now_iso()})
    st = ingest([item("Necesito alguien para desbrozar una parcela grande en Busot este finde", "https://x/p2", author="Z")], src)
    assert st["new"] == 0
    assert db.one("SELECT reason FROM discards ORDER BY id DESC")["reason"] in ("parecido_com_rejeitado", "duplicada")


def test_learning_does_not_block_good_requests():
    from app.textutil import learned_similarity
    bad = "MINI RETROEXCAVADORA 4.840 € Multiprovincia MINI EXCAVADORA BAIMSE BM10 MOTOR KOPP"
    assert learned_similarity(bad, "MINI EXCAVADORA 3.900 € BAIMSE BM10 nueva, motor KOPP") >= 0.6
    rej = "Me ofrezco como limpiadora por horas en Alicante, experiencia y referencias"
    assert learned_similarity(rej, "Busco limpiadora por horas en Alicante para mi piso") < 0.6


def test_facebook_new_layout_items(src):
    from app.pipeline import date_from_text
    assert date_from_text("Operario", "Jhön Câcęrės 1h, há ± uma hora Sexta, 4 de dezembro de 2026 às 10:57 ·")
    c = classify_rules("", "Operario de Fábrica Alimentaria 13€/H +34 666 91 57 52")
    assert c["category_slug"] == "emprego" and c["intent"] == "procura_profissional"
    it = {"platform": "facebook", "url": "https://www.facebook.com/groups/2822319858096398/user/100008113895207/",
          "text": "Operario de Fábrica Alimentaria 13€/H +34 666 91 57 52", "author_name": "Jhön",
          "header": "Jhön Câcęrės 1h, há ± uma hora", "published": None}
    it2 = dict(it, text="Se necesita camarero para fin de semana en Alicante, 12€/hora, llamar 611 222 333")
    st = ingest([it, it2], src)
    assert st["new"] == 2


def test_reread_is_silent_and_group_modes(src):
    it = {"platform": "facebook", "url": "https://www.facebook.com/groups/1/user/9/", "author_name": "Marta",
          "text": "Se busca cuidadora para señora mayor en San Juan, salario 1200 euros, interna", "published": "2 h"}
    assert ingest([it], src)["new"] == 1
    n_disc = db.scalar("SELECT COUNT(*) AS n FROM discards")
    st = ingest([dict(it), dict(it)], src)
    assert st["new"] == 0 and st["known"] == 2
    assert db.scalar("SELECT COUNT(*) AS n FROM discards") == n_disc
    from app.api import _ext_tasks
    g = [{"id": 1, "name": "g", "url": "https://www.facebook.com/groups/1/", "region": "Alicante",
          "last_read_at": db.now_iso(), "deep_reads": 3}]
    t = _ext_tasks({"extension_groups_per_cycle": 5}, [], g, {"last_success_at": None})
    assert t[0]["deep"] is False and t[0]["max_rounds"] == 40
    g[0]["deep_reads"] = 1
    assert _ext_tasks({}, [], g, {"last_success_at": None})[0]["deep"] is True


def test_employer_beats_experience_words():
    for t in ["SE BUSCA CUIDADORA INTERNA EN ALICANTE CAPITAL Buscamos una persona responsable, cariñosa y con experiencia en el cuidado de personas mayores para atender a una señora",
              "Se necesita camarero con experiencia para fines de semana en Elche",
              "Buscamos limpiadora con años de experiencia, interesadas enviar mensaje",
              "Necesitamos albañil con experiencia para obra en San Vicente"]:
        assert classify_rules("", t)["intent"] == "procura_profissional", t
    for t in ["Hola, mi nombre es Maruja, tengo 53 años y cuento con experiencia en limpieza, busco trabajo",
              "Soy cuidadora con experiencia, busco empleo interna en Alicante"]:
        assert classify_rules("", t)["intent"] in ("oferece_servico", "empresa_anuncia"), t


def test_salary_means_vacancy():
    for t in ["Familia en Alicante: cuidadora interna, pagamos 1.100€ al mes, alta en la seguridad social",
              "Señora mayor necesita compañía por las tardes en San Juan, se paga 9€ la hora"]:
        assert classify_rules("", t)["intent"] == "procura_profissional", t


def test_home_only_sites_first_then_groups():
    from app.api import _ext_tasks
    g = [{"id": i, "name": f"g{i}", "url": f"https://www.facebook.com/groups/{i}/", "region": "Alicante",
          "module": "home", "last_read_at": None, "deep_reads": 0} for i in range(4)]
    pages = [(f"https://site{i}.es/x", "home") for i in range(5)]
    t = _ext_tasks({"run_modules": ["home"]}, pages, g, {"last_success_at": None})
    assert [x["type"] for x in t] == ["page"] * 5 + ["group"] * 4
    assert all(x["scroll_rounds"] >= 10 for x in t if x["type"] == "page")
