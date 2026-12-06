import pytest

from app import clientes, config, db, seed
from app.engine import ENGINE, ingest
from app.home import classify_home, detect_city, is_agency, portal_pages
from tests.conftest import src  # noqa: F401


def C(t, **kw):
    return classify_home("", t, **kw)


def test_home_rules():
    c = C("Se alquila habitación en piso compartido en Getafe, 350€ al mes, gastos incluidos. 612345678")
    assert (c["category_slug"], c["intent"], c["price"], c["location_name"], c["in_area"]) == ("home-quarto", "aluga", 350, "Getafe", True)
    c = C("Alquilo piso de 3 habitaciones en Sabadell, 850€/mes, larga temporada")
    assert (c["category_slug"], c["intent"], c["price"], c["location_name"]) == ("home-3", "aluga", 850, "Sabadell")
    assert C("Estudio en alquiler en Málaga, 600 € al mes")["category_slug"] == "home-estudio"
    assert C("Alquilo casa de 5 dormitorios en Granada 1500€/mes")["category_slug"] == "home-4"
    assert C("Alquilo casa de 4 habitaciones en Murcia, 1.400€/mes")["price"] == 1400
    assert C("Busco habitación en Madrid para estudiante, presupuesto 300€")["intent"] == "procura_casa"
    assert C("Se vende piso de 4 habitaciones en Elche, 120.000 €")["intent"] == "venda"
    c = C("Alquilo apartamento de 2 habitaciones en Benidorm 900€/mes")
    assert c["intent"] == "aluga" and c["in_area"] is False
    assert C("Apartamento vacacional Alicante 80€ por noche")["intent"] == "por_noite"
    c = C("Alquiler de temporada en Valencia, piso 2 dormitorios de septiembre a junio, 650€/mes")
    assert (c["intent"], c["term"], c["category_slug"]) == ("aluga", "temporada", "home-2")


def test_city_detection():
    assert detect_city("Piso en Getafe (Madrid) 900€") == "Getafe"
    assert detect_city("Habitación en Pozuelo de Alarcón (Madrid)") is None      # fora das 22 cidades
    assert detect_city("Alquilo hab en Elx") == "Elche"
    assert detect_city("Piso en L'Hospitalet de Llobregat") == "L'Hospitalet de Llobregat"
    assert detect_city("Bonito piso en la calle Valencia", "Madrid", strict=True) == "Madrid"
    assert detect_city("sin ciudad", "Zaragoza") == "Zaragoza"


def test_agency_detection():
    assert not is_agency("Particular. Alquilo mi piso, sin comisión de agencia, abstenerse inmobiliarias")
    assert is_agency("Hermosilla Gestión Inmobiliaria alquila estupendo piso, honorarios 1 mes")
    assert is_agency("texto neutro", seller="profesional")
    assert not is_agency("Inmobiliaria mencionada", seller="particular")


def test_portal_pages():
    p = portal_pages()
    assert len([x for x in p if "idealista" in x["url"]]) == 44
    assert all("vendedor=part" in x["url"] for x in p if "milanuncios" in x["url"])
    assert any(x["url"].startswith("https://www.idealista.com/alquiler-habitacion/hospitalet-de-llobregat-barcelona/") for x in p)


# ---------------------------------------------------------------- robô SERVIA Home (APP_MODE=home)
@pytest.fixture
def home_mode(monkeypatch):
    monkeypatch.setattr(config, "IS_HOME", True)
    monkeypatch.setattr(config, "APP_MODE", "home")
    for t in ("settings", "sources", "fb_groups", "categories"):
        db.execute(f"DELETE FROM {t}")
    seed.run()
    clientes.init_schema()
    db.set_setting("phase", "continuo")
    sid = db.insert("sources", {"name": "idealista (extensão — Home)", "connector": "extension", "module": "home",
                                "config": {"platform": "idealista.com"}, "active": 1, "status": "funcionando",
                                "created_at": db.now_iso()})
    return db.one("SELECT * FROM sources WHERE id=?", (sid,))


def item(n, text, **kw):
    d = {"platform": "idealista.com", "url": f"https://www.idealista.com/inmueble/{n}/", "text": text, "published": "2 h"}
    d.update(kw)
    return d


def test_home_mode_only_private_with_phone(home_mode):
    st = ingest([
        item(1, "Piso en Chamberí, 2 habitaciones, 1.100€/mes. Teléfono: 612 345 678", seller="particular",
             city_hint="Madrid", city_strict=True),
        item(2, "Piso en Chamberí 3 habitaciones 1.500€/mes. Teléfono: 611 222 333", seller="profesional",
             city_hint="Madrid", city_strict=True),
        item(3, "Habitación en piso compartido 400€ al mes, gastos incluidos", seller="particular",
             city_hint="Madrid", city_strict=True),
        item(4, "Se alquila habitación 380€/mes en Getafe (Madrid), llamar 633 444 555"),
        item(5, "Gestión inmobiliaria Sol alquila estudio 700€/mes. 655 111 222", city_hint="Sevilla", city_strict=True),
    ], home_mode)
    assert st["new"] == 3          # o sem telefone entra como "terceiros"
    rows = db.query("SELECT * FROM opportunities ORDER BY id")
    with_phone = [r for r in rows if r["phone"]]
    assert {r["location_name"] for r in with_phone} == {"Madrid", "Getafe"}
    assert any(r["phone"] == "+34612345678" and r["module"] == "home" for r in with_phone)
    ter = [r for r in rows if r["third_party"]]
    assert len(ter) == 1 and not ter[0]["phone"] and ter[0]["url"]
    reasons = {r["reason"] for r in db.query("SELECT reason FROM discards")}
    assert "imobiliaria" in reasons


def test_home_portal_ignores_dates_in_text(home_mode):
    st = ingest([item(9, "Habitación en Calle Sol, Madrid 400€/mes. Disponible desde el 1 de enero de 2026. 611 222 333",
                      city_hint="Madrid", city_strict=True, published=None)], home_mode)
    assert st["new"] == 1
    st = ingest([item(10, "Piso en Madrid 2 hab. 900€/mes. 622 333 444", city_hint="Madrid", city_strict=True,
                      published="hace 3 horas")], home_mode)
    o = db.one("SELECT published_at FROM opportunities WHERE url LIKE '%/10/'")
    assert st["new"] == 1 and o["published_at"]


def test_review_marks_gone(home_mode):
    from app import api
    ingest([item(11, "Habitación en Madrid 450€/mes 633 111 222", city_hint="Madrid", city_strict=True)], home_mode)
    oid = db.one("SELECT id FROM opportunities WHERE url LIKE '%/11/'")["id"]
    tasks = api.review_tasks()
    assert tasks and tasks[0]["city"].startswith("__review__:")
    api.apply_review([{"id": oid, "ok": True, "gone": True, "images": []}])
    assert db.one("SELECT status FROM opportunities WHERE id=?", (oid,))["status"] == "revisao"


def test_home_round_once(home_mode):
    from app import api
    ENGINE.start_round("teste")
    s = db.all_settings()
    tasks = api._build_tasks(s, True)
    assert tasks and all(t["module"] == "home" and t.get("known_stop") == 10 for t in tasks)
    assert any(t.get("city") == "Madrid" and t.get("strict") for t in tasks)
    ENGINE.finish_round()
    assert db.get_setting("engine_state") == "parado" and not db.get_setting("round_once")
    assert ENGINE.next_slot()


def test_home_schedule_starts_once(home_mode, monkeypatch):
    from datetime import datetime
    from app import dates
    fake = datetime(2026, 12, 5, 10, 5, tzinfo=dates.TZ)
    monkeypatch.setattr(dates, "now_local", lambda: fake)
    ENGINE._schedule_tick()
    assert db.get_setting("engine_state") == "rodando" and db.get_setting("last_scheduled_slot") == "2026-12-05 10:00"
    ENGINE.finish_round()
    ENGINE._schedule_tick()      # mesmo horário: não repete
    assert db.get_setting("engine_state") == "parado"


def test_client_password_rules():
    assert clientes.password_problems("abc") == ["min8", "mayus", "numero", "simbolo"]
    assert clientes.password_problems("Casa2026!") == []


def test_client_months_and_expiry():
    from datetime import datetime, timedelta, timezone
    from app.dates import TZ
    d = clientes.add_months(datetime(2026, 12, 5, 10, 0, tzinfo=TZ), 1)
    assert (d.year, d.month, d.day) == (2027, 1, 5)
    d = clientes.add_months(datetime(2027, 1, 31, 10, 0, tzinfo=TZ), 1)
    assert (d.month, d.day) == (2, 28)
    d = clientes.add_months(datetime(2026, 12, 5, 10, 0, tzinfo=TZ), 12)
    assert (d.year, d.month, d.day) == (2027, 12, 5)
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    fut = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert clientes.effective_status({"status": "aprobado", "expires_at": past}) == "vencido"
    assert clientes.effective_status({"status": "aprobado", "expires_at": fut}) == "aprobado"
    assert clientes.effective_status({"status": "pendiente", "expires_at": None}) == "pendiente"


def test_check_round_only_checks(home_mode):
    from app import api
    from app.engine import ENGINE
    db.insert("opportunities", {"module": "home", "status": "nova", "url": "https://www.idealista.com/inmueble/12345678/",
                                "platform": "idealista.com", "text": "piso", "discovered_at": db.now_iso()})
    ENGINE.start_round("teste", kind="check")
    tasks = api._build_tasks(db.all_settings(), True)
    assert tasks and all(t["key"].startswith("k:") and t["known_stop"] == 0 for t in tasks)
    ENGINE.finish_round()
    assert db.get_setting("round_kind") == "busca"


def test_login_lockout_and_password_change(home_mode):
    from starlette.testclient import TestClient
    from app import auth
    from app.main import app
    if not db.one("SELECT id FROM users WHERE username='adm'"):
        db.insert("users", {"username": "adm", "password_hash": auth.hash_password("Velha#2026x"), "role": "admin",
                            "active": 1, "created_at": db.now_iso()})
    c = TestClient(app)
    for _ in range(10):
        assert c.post("/api/login", json={"username": "adm", "password": "errada"}).status_code == 401
    assert c.post("/api/login", json={"username": "adm", "password": "Velha#2026x"}).status_code == 429
    db.set_setting("login_fails", {})
    assert c.post("/api/login", json={"username": "adm", "password": "Velha#2026x"}).status_code == 200
    r = c.post("/api/me/password", json={"current": "Velha#2026x", "new": "fraca", "confirm": "fraca"})
    assert r.status_code == 400
    r = c.post("/api/me/password", json={"current": "Velha#2026x", "new": "Nova#Senha2026", "confirm": "Nova#Senha2026"})
    assert r.status_code == 200
    db.set_setting("login_fails", {})
    assert c.post("/api/login", json={"username": "adm", "password": "Nova#Senha2026"}).status_code == 200


def test_invites_and_points(home_mode):
    from starlette.testclient import TestClient
    from app import auth
    from app.main import app
    if not db.one("SELECT id FROM users WHERE username='adm2'"):
        db.insert("users", {"username": "adm2", "password_hash": auth.hash_password("Adm#Senha2026"), "role": "admin",
                            "active": 1, "created_at": db.now_iso()})
    db.set_setting("login_fails", {})
    a = TestClient(app)
    assert a.post("/api/login", json={"username": "adm2", "password": "Adm#Senha2026"}).status_code == 200
    assert a.post("/api/convites", json={"name": "Anderson Silva", "email": "and@x.com", "code": "anderson10"}).status_code == 200
    assert a.post("/api/convites", json={"name": "Outro", "code": "ANDERSON10"}).status_code == 409
    rid = a.get("/api/convites").json()["items"][0]["id"]
    # link guarda o código e abre o cadastro
    c = TestClient(app)
    r = c.get("/invite/Anderson10", follow_redirects=False)
    assert r.status_code == 303 and "registro=1" in r.headers["location"] and "sh_ref=anderson10" in r.headers["set-cookie"]
    base = {"nombre": "Cliente Teste", "telefono": "+34600000001", "password": "Cliente#2026"}
    r = c.post("/api/c/register", json={**base, "email": "c1@x.com", "codigo": "naoexiste"})
    assert r.status_code == 400 and r.json()["error"] == "codigo_invalido"
    assert TestClient(app).post("/api/c/register", json={**base, "email": "c1@x.com", "codigo": "anderson10"}).status_code == 200
    assert TestClient(app).post("/api/c/register", json={**base, "email": "c2@x.com"}).status_code == 200   # sem código
    cid = db.one("SELECT id FROM clients WHERE email='c1@x.com'")["id"]
    a.patch(f"/api/clients/{cid}", json={"status": "aprobado", "months": 1})
    a.patch(f"/api/clients/{cid}", json={"status": "aprobado", "months": 1, "renew": True})   # renovar não conta de novo
    ref = db.one("SELECT * FROM referrers WHERE id=?", (rid,))
    assert (ref["points"], ref["total"]) == (1, 1)
    a.post(f"/api/convites/{rid}", json={"action": "zerar"})
    ref = db.one("SELECT * FROM referrers WHERE id=?", (rid,))
    assert (ref["points"], ref["total"]) == (0, 1)
    lst = a.get(f"/api/convites/{rid}").json()
    assert [x["email"] for x in lst["items"]] == ["c1@x.com"] and lst["referrer"]["cadastros"] == 1
    a.post(f"/api/convites/{rid}", json={"action": "arquivar"})
    r = TestClient(app).post("/api/c/register", json={**base, "email": "c3@x.com", "codigo": "ANDERSON10"})
    assert r.status_code == 400
    assert "Anderson" in str(a.get("/api/clients").json())
    assert a.get("/api/convites").json()["items"][0]["code"] == "anderson10"   # guarda como foi escrito
    a.post(f"/api/convites/{rid}", json={"action": "excluir"})
    assert not db.one("SELECT id FROM referrers WHERE id=?", (rid,))
    assert db.one("SELECT referrer_id FROM clients WHERE email='c1@x.com'")["referrer_id"] is None


def test_home_page_has_prices_in_html(home_mode):
    from starlette.testclient import TestClient
    from app.main import app
    h = TestClient(app).get("/").text
    assert 'application/ld+json' in h and '"priceCurrency": "EUR"' in h and 'rel="canonical"' in h
    assert '<div class="plans" id="plans"><div class="plan' in h and "Bizum" in h
    assert h.count("<h1") == 1
    assert "Sitemap:" in TestClient(app).get("/robots.txt").text
