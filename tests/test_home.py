from app import db
from app.classifier import _load_taxonomy
from app.engine import ingest
from app.home import classify_home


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
    assert C("Busco habitación en Alicante para estudiante, presupuesto 300€")["intent"] == "procura_casa"
    assert C("Se vende piso de 4 habitaciones en Elche, 120.000 €")["intent"] == "venda"
    c = C("Alquilo apartamento de 2 habitaciones en Benidorm 900€/mes")
    assert c["intent"] == "aluga" and c["in_area"] is False
    c = C("Se busca compañera de piso en Elche, habitación disponible 300€")
    assert (c["category_slug"], c["intent"]) == ("home-quarto", "aluga")
    assert C("Alugo quarto em Alicante, 300 euros por mês, contas incluídas")["category_slug"] == "home-quarto"
    c = C("Room available in shared flat, Playa de San Juan, 400€/month")
    assert (c["category_slug"], c["intent"]) == ("home-quarto", "aluga")
    assert C("Apartamento vacacional Alicante 80€ por noche")["intent"] == "temporada"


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
