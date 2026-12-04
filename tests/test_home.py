from app import db
from app.classifier import _load_taxonomy
from app.engine import ingest
from app.home import classify_home
from tests.conftest import src  # noqa: F401


def C(t):
    _, locs = _load_taxonomy()
    return classify_home("", t, locs)


def test_home_rules():
    c = C("Se alquila habitación en piso compartido en Carolinas, 350€ al mes, gastos incluidos. 612345678")
    assert (c["category_slug"], c["intent"], c["price"], c["location_name"], c["in_area"]) == ("home-quarto", "aluga", 350, "Carolinas", True)
    c = C("Alquilo piso de 3 habitaciones en San Vicente del Raspeig, 850€/mes, larga temporada")
    assert (c["category_slug"], c["intent"], c["price"]) == ("home-3", "aluga", 850)
    assert C("Estudio en alquiler en Torrevieja, 600 € al mes")["category_slug"] == "home-estudio"
    assert C("Alquilo casa de 5 dormitorios en El Campello 1500€/mes")["category_slug"] == "home-4"
    assert C("Alquilo casa de 4 habitaciones en El Campello, 1.400€/mes")["price"] == 1400
    assert C("Busco habitación en Alicante para estudiante, presupuesto 300€")["intent"] == "procura_casa"
    assert C("Se vende piso de 4 habitaciones en Elche, 120.000 €")["intent"] == "venda"
    c = C("Alquilo apartamento de 2 habitaciones en Benidorm 900€/mes")
    assert c["intent"] == "aluga" and c["in_area"] is False
    c = C("Se busca compañera de piso en Elche, habitación disponible 300€")
    assert (c["category_slug"], c["intent"]) == ("home-quarto", "aluga")
    assert C("Alugo quarto em Alicante, 300 euros por mês, contas incluídas")["category_slug"] == "home-quarto"
    c = C("Room available in shared flat, Playa de San Juan, 400€/month")
    assert (c["category_slug"], c["intent"]) == ("home-quarto", "aluga")
    assert C("Apartamento vacacional Alicante 80€ por noche")["intent"] == "por_noite"
    c = C("Alquiler de temporada en Torrevieja, piso 2 dormitorios de septiembre a junio, 650€/mes")
    assert (c["intent"], c["term"], c["category_slug"]) == ("aluga", "temporada", "home-2")
    for t in ["Tengo una habitación libre en San Blas, 320€ gastos incluidos", "Busco inquilina para habitación en Elche 280€",
              "Habitación en alquiler zona Benalúa, 350 euros", "Ofrezco habitación para chica en Carolinas",
              "Se arrienda cuarto en Alicante centro 300€", "Temos quarto para alugar em Alicante 300 euros",
              "Looking for a flatmate in Playa de San Juan, room 450€", "Piso para compartir en San Vicente, disponible desde enero 290€"]:
        c = C(t)
        assert c["intent"] == "aluga" and c["category_slug"] == "home-quarto", t


def test_home_pipeline_separate_from_services():
    sid = db.insert("sources", {"name": "home-fb", "connector": "extension", "config": {"platform": "facebook"},
                                "module": "home", "active": 1, "status": "funcionando", "created_at": db.now_iso()})
    src = db.one("SELECT * FROM sources WHERE id=?", (sid,))
    st = ingest([{"platform": "facebook", "url": "https://www.facebook.com/groups/1/user/5/", "author_name": "Ana",
                  "text": "Se alquila habitación en Benalúa 380€ al mes, chica, 611222333", "published": "3 h"},
                 {"platform": "facebook", "url": "https://www.facebook.com/groups/1/user/6/", "author_name": "Leo",
                  "text": "Busco piso de 2 habitaciones en Alicante urgente", "published": "1 h"}], src, module="home")
    assert st["new"] == 1
    o = db.one("SELECT * FROM opportunities")
    assert (o["module"], o["category_slug"], o["price"], o["phone"]) == ("home", "home-quarto", 380, "+34611222333")


def test_rental_in_services_group_goes_to_home(src):
    st = ingest([{"platform": "facebook", "url": "https://www.facebook.com/groups/9/user/1/", "author_name": "Rosa",
                  "text": "Alquilo habitación en Carolinas para chica, 350€ al mes, 633444555", "published": "1 h"},
                 {"platform": "facebook", "url": "https://www.facebook.com/groups/9/user/2/", "author_name": "Leo",
                  "text": "Se busca limpiadora para piso en Alicante, 3 horas semanales", "published": "1 h"}], src)
    assert st["new"] == 2 and st["to_home"] == 1
    mods = {r["module"]: r["category_slug"] for r in db.query("SELECT module, category_slug FROM opportunities")}
    assert mods == {"home": "home-quarto", "servicos": "limpeza"}


def test_page_post_with_profile_link_enters(src):
    st = ingest([{"platform": "facebook", "url": "https://www.facebook.com/InmoCarolinas", "author_name": "Inmo Carolinas",
                  "text": "¡HABITACIÓN DISPONIBLE EN CAROLINAS ALTAS! Se alquila habitación en piso compartido, 350€ al mes",
                  "published": "2 h"},
                 {"platform": "facebook", "url": "https://www.facebook.com/groups/12345/", "author_name": "X",
                  "text": "Se alquila habitación en Benalúa 300€ al mes", "published": "1 h"}], src)
    assert st["new"] == 1 and st["to_home"] == 2


def test_live_in_caregiver_job_is_not_rental(src):
    t = ("SE BUSCA CUIDADORA INTERNA EN ALICANTE CAPITAL Buscamos una persona responsable, cariñosa y con experiencia "
         "en el cuidado de personas mayores. Habitación propia, salario 1.100€ al mes, contrato.")
    assert C(t)["intent"] != "aluga"
    st = ingest([{"platform": "facebook", "url": "https://www.facebook.com/groups/9/user/3/", "author_name": "Fam",
                  "text": t, "published": "1 h"}], src)
    assert st["new"] == 1
    assert db.one("SELECT module, category_slug FROM opportunities")["module"] == "servicos"


def test_home_clear_nophone_route_exists():
    from app import api
    assert any(getattr(r, "path", "") == "/api/home/clear_nophone" for r in api.routes)
