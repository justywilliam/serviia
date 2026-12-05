"""SERVIIA Home — classificação de anúncios de ALUGUEL (quem está alugando quarto, estudio, piso ou casa).
Entra: quem oferece para alugar (particular ou imobiliária). Fica fora: quem procura casa, venda, temporada turística."""
import re

from .textutil import contains_term, extract_phones, normalize, strip_accents

# quem está ALUGANDO (ES / PT / EN) — as muitas formas de escrever um anúncio de aluguel
OFFER = re.compile(
    r"\b(alquilo|alquilamos|alquila|se alquila|se alquilan|en alquiler|para alquilar|alquiler de (habitacion|habitaciones|piso|apartamento|estudio|casa|chalet|bungalow|atico|duplex)|"
    r"(habitacion|habitaciones|piso|apartamento|estudio|casa|chalet|bungalow|atico|duplex|vivienda|cuarto) (en|de) alquiler|"
    r"alquiler (habitacion|piso|apartamento|estudio|casa)|se arrienda|arriendo|arrendamos|subarriendo|cedo (mi |una |)(habitacion|piso)|"
    r"ofrezco (una |mi |)(habitacion|piso|estudio|cuarto|apartamento)|tengo (una |)(habitacion|cuarto) (libre|disponible|para alquilar)|"
    r"tenemos (una |)(habitacion|cuarto) (libre|disponible)|"
    r"disponible|disponibles|queda libre|quedan libres|habitacion libre|libre ya|libre a partir|libre desde|disponible desde|disponible a partir|"
    r"entrada inmediata|a estrenar|para entrar a vivir|"
    r"se busca (companero|companera|chica|chico|persona|inquilino|inquilina|inquilinos|pareja) (de piso|para compartir|para (la )?habitacion|para el piso)?|"
    r"busco (companero|companera|inquilino|inquilina|inquilinos|chica para compartir|chico para compartir|persona para compartir)|"
    r"buscamos (companero|companera|inquilino|inquilina|chica|chico|persona)|piso para compartir|se comparte piso|habitacion para (chica|chico|pareja|estudiante|persona)|"
    r"gastos incluidos|mes de fianza|fianza|deposito|se renta|rento|traspaso habitacion|"
    r"alugo|alugamos|aluga se|alugase|aluguel de quarto|quarto para alugar|quarto disponivel|quartos disponiveis|vaga em quarto|temos quarto|"
    r"apartamento para alugar|casa para alugar|arrendo|"
    r"for rent|to rent|to let|room available|rooms available|available now|available from|room to rent|flat to rent|long term rental|"
    r"looking for (a )?(flatmate|roommate|tenant))\b")
# quem PROCURA casa (não interessa)
SEEK = re.compile(
    r"\b(busco|buscamos|buscando|necesito|necesitamos|estoy buscando|estamos buscando|ando buscando) (una |un |algo |)(habitacion|piso|casa|estudio|"
    r"apartamento|alquiler|vivienda|cuarto|donde vivir|algo)|\b(alguien (alquila|sabe de|conoce)|se busca (piso|habitacion|casa|estudio))|"
    r"\b(procuro|procuramos|preciso de|estou procurando) (um |uma |)(quarto|casa|apartamento|kitnet|lugar)|"
    r"\b(looking for|need|searching for) (a |an |)(room|flat|apartment|house|studio|place)\b")
SALE = re.compile(r"\b(se vende|vendo (piso|casa|apartamento|chalet|estudio|atico|duplex)|en venta|venta de (piso|casa)|precio de venta|"
                  r"hipoteca|compro piso|inversion|rentabilidad|for sale|a venda|vende se)\b")
# por noite / dias / férias curtas = fora. Temporada (meses) = entra.
NIGHTLY = re.compile(r"\b(por noche|la noche|noches|por dia|por dias|el dia|fin de semana|airbnb|booking|"
                     r"por semana|semanas sueltas|per night|a night|nightly|por noite|diaria|diarias)\b")
SEASON = re.compile(r"\b(temporada|de temporada|por temporada|por meses|curso escolar|estudiantes|de septiembre a junio|"
                    r"hasta junio|media estancia|corta estancia|meses|seasonal|winter let)\b")
LONG = re.compile(r"\b(larga temporada|larga estancia|long term|todo el ano|anual|indefinido)\b")
HOLIDAY = NIGHTLY
# cara de TRABALHO (vaga de interna oferece "habitación" mas não é aluguel)
JOB = re.compile(r"\b(cuidadora|cuidador|interna|interno|externa|limpiadora|asistenta|empleada|trabajo|empleo|sueldo|salario|"
                 r"contrato|horario|jornada|curriculum|cv|ninera|canguro|camarero|camarera|cocinera|cocinero|peon|operario|"
                 r"vaga|emprego|trabalho|job|hiring|salary)\b")
EXPLICIT_RENT = re.compile(r"\b(se alquila|se alquilan|alquilo|alquilamos|en alquiler|alquiler de (habitacion|piso|apartamento|estudio|casa)|"
                           r"habitacion (disponible|libre) (en|para)|alugo|aluga se|for rent|to let|room available|se arrienda|arriendo)\b")

ROOM_WORDS = r"(habitaciones|habitacion|hab|dormitorios|dormitorio|dorm|quartos|quarto|bedrooms|bedroom|rooms|room)"
N_ROOMS = re.compile(r"\b(\d)\s?" + ROOM_WORDS + r"\b")
WORD_NUM = {"una": 1, "un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "um": 1, "uma": 1, "dois": 2,
            "duas": 2, "tres_pt": 3, "quatro": 4, "one": 1, "two": 2, "three": 3, "four": 4}
W_ROOMS = re.compile(r"\b(una|un|uno|dos|tres|cuatro|cinco|um|uma|dois|duas|quatro|one|two|three|four)\s" + ROOM_WORDS + r"\b")
SINGLE_ROOM = re.compile(r"\b(alquilo|se alquila|alquilamos|disponible|libre|ofrezco|alugo|aluga se|room|quarto) (una |um |uma |a |)"
                         r"(habitacion|cuarto|quarto|room)\b|\b(habitacion|quarto|room) (doble|individual|privada|en piso compartido|"
                         r"disponible|libre|amueblada|exterior|interior|para chica|para chico|para estudiante)|"
                         r"\b(piso compartido|compartir piso|piso para compartir|para compartir|se comparte piso|compartido|companero de piso|companera de piso|"
                         r"inquilina para habitacion|inquilino para habitacion|flatshare|shared flat|flatmate|roommate|vaga em quarto)\b")
STUDIO = re.compile(r"\b(estudio|studio|loft|kitnet|apartamento de 1 ambiente)\b")
PRICE = re.compile(r"(\d{1,2}[.,]\d{3}|\d{2,4})\s?(€|eur\b|euros\b)\s?(/\s?mes|al mes|mensuales|mes|/month|per month|por mes)?", re.I)

CATEGORIES = [  # slug, nome
    ("home-quarto", "Quartos (habitaciones)"),
    ("home-estudio", "Estúdios"),
    ("home-1", "1 quarto"),
    ("home-2", "2 quartos"),
    ("home-3", "3 quartos"),
    ("home-4", "4 quartos ou mais"),
    ("home-outros", "Piso / casa (nº de quartos não informado)"),
]

# ---------------------------------------------------------------- cidades do SERVIA Home
# nome, província, principal?, apelidos, slug no idealista
CITIES = [
    ("Madrid", "Madrid", True, [], "madrid-madrid"),
    ("Barcelona", "Barcelona", True, [], "barcelona-barcelona"),
    ("Valencia", "Valencia", True, ["València"], "valencia-valencia"),
    ("Málaga", "Málaga", True, [], "malaga-malaga"),
    ("Sevilla", "Sevilla", True, ["Seville"], "sevilla-sevilla"),
    ("Alicante", "Alicante", True, ["Alacant"], "alicante-alacant-alicante"),
    ("Murcia", "Murcia", True, [], "murcia-murcia"),
    ("Zaragoza", "Zaragoza", True, [], "zaragoza-zaragoza"),
    ("Granada", "Granada", True, [], "granada-granada"),
    ("Palma de Mallorca", "Baleares", True, ["Palma"], "palma-de-mallorca-balears-illes"),
    ("Elche", "Alicante", False, ["Elx"], "elche-elx-alicante"),
    ("Cartagena", "Murcia", False, [], "cartagena-murcia"),
    ("Móstoles", "Madrid", False, [], "mostoles-madrid"),
    ("Alcalá de Henares", "Madrid", False, [], "alcala-de-henares-madrid"),
    ("Leganés", "Madrid", False, [], "leganes-madrid"),
    ("Getafe", "Madrid", False, [], "getafe-madrid"),
    ("Fuenlabrada", "Madrid", False, [], "fuenlabrada-madrid"),
    ("Alcorcón", "Madrid", False, [], "alcorcon-madrid"),
    ("Terrassa", "Barcelona", False, ["Tarrasa"], "terrassa-barcelona"),
    ("Badalona", "Barcelona", False, [], "badalona-barcelona"),
    ("Sabadell", "Barcelona", False, [], "sabadell-barcelona"),
    ("L'Hospitalet de Llobregat", "Barcelona", False, ["Hospitalet de Llobregat", "L Hospitalet", "Hospitalet"],
     "hospitalet-de-llobregat-barcelona"),
]
CITY_NAMES = [c[0] for c in CITIES]
PROVINCES = ["Madrid", "Barcelona", "Valencia", "Málaga", "Sevilla", "Alicante", "Murcia", "Zaragoza", "Granada", "Baleares"]
# no Milanuncios as páginas são por província (cobrem a capital e os pueblos)
MILANUNCIOS_PROV = {"Madrid": "madrid", "Barcelona": "barcelona", "Valencia": "valencia", "Málaga": "malaga",
                    "Sevilla": "sevilla", "Alicante": "alicante", "Murcia": "murcia", "Zaragoza": "zaragoza",
                    "Granada": "granada", "Baleares": "baleares"}


def city_label(name):
    """Como aparece nos painéis: capital = 'Madrid'; pueblo = 'Getafe (Madrid)'."""
    for n, prov, main, _, _ in CITIES:
        if n == name:
            return n if main else f"{n} ({prov})"
    return name or ""


def cities_for_panel():
    return [{"name": n, "label": city_label(n), "province": prov, "principal": main} for n, prov, main, _, _ in CITIES]


def _city_terms():
    # pueblos primeiro e nomes mais longos primeiro: "Alcalá de Henares, Madrid" é Alcalá, não Madrid
    rows = []
    for n, prov, main, aliases, _ in CITIES:
        for t in [n] + aliases:
            rows.append((0 if not main else 1, -len(t), n, normalize(t)))
    return [(n, t) for _, _, n, t in sorted(rows)]


PROV_PAREN = re.compile(r"\(\s*(madrid|barcelona|valencia|malaga|sevilla|alicante|alacant|murcia|zaragoza|granada|baleares|"
                        r"illes balears|islas baleares|balears)\s*\)")


def detect_city(text, hint=None, strict=False):
    """Cidade do anúncio. strict=True: a página lida já é de uma cidade (Idealista por cidade) e ela vale.
    Senão o que está escrito no texto vale mais, e a cidade do grupo (hint) é o último recurso.
    'Getafe (Madrid)' é Getafe: a província entre parênteses não conta como cidade."""
    if strict and hint in CITY_NAMES:
        return hint
    raw = PROV_PAREN.sub(" ", strip_accents((text or "").lower()))
    norm = normalize(raw)
    for name, term in _city_terms():
        if contains_term(norm, term):
            return name
    return hint if hint in CITY_NAMES else None


# ---------------------------------------------------------------- particular x imobiliária
NOT_AGENCY = re.compile(r"\b(sin|no|abstenerse|abstener|nada de|sin intervencion de|libre de)\s+(\w+\s+){0,2}"
                        r"(agencias?|inmobiliarias?|intermediarios?|comision(es)?( de agencia)?|honorarios)\b")
AGENCY = re.compile(r"\b(inmobiliaria|inmobiliarias|agencia inmobiliaria|nuestra agencia|nuestra inmobiliaria|gestion inmobiliaria|"
                    r"asesores inmobiliarios|grupo inmobiliario|honorarios|comision de agencia|comision agencia|gastos de agencia|"
                    r"real estate|realty|api colegiado|agente inmobiliario|consultora inmobiliaria|inmo [a-z]+|"
                    r"profesional inmobiliario|ref\.? ?\d{3,}|referencia:? ?\d{3,}|visitas con cita previa en nuestra oficina)\b")


def is_agency(text, seller=None):
    """True = imobiliária/profissional (não entra). seller vem do site quando ele informa (particular/profesional)."""
    if seller == "profesional":
        return True
    if seller == "particular":
        return False
    norm = NOT_AGENCY.sub(" ", normalize(text or ""))
    return bool(AGENCY.search(norm))


def parse_price(text):
    best = None
    for m in PRICE.finditer(text or ""):
        v = int(re.sub(r"[.,]", "", m.group(1)))
        if 80 <= v <= 6000:  # aluguel mensal plausível
            if m.group(3) or best is None:
                best = v
                if m.group(3):
                    break
    return best


def parse_rooms(norm):
    m = N_ROOMS.search(norm)
    if m:
        return int(m.group(1))
    m = W_ROOMS.search(norm)
    if m:
        return WORD_NUM.get(m.group(1), None)
    return None


# página de busca que só tem quartos (o próprio site já separa)
ROOM_PAGE = re.compile(r"alquiler-habitacion|pisos-compartidos|alquilar-habitacion|/habitaciones/", re.I)
# "Habitación en Calle X" (card do idealista), "alquilo habitación en piso de 4", "4 chicas", "compartir piso"...
ROOM_TEXT = re.compile(r"^\W*(\d+ \d+ )?(\w+ ){0,6}?habitacion (en|dentro de|disponible en|libre en) |"
                       r"\b(alquilo|alquila|se alquila|alquilamos|ofrezco|tengo|disponible) (una |mi |)(habitacion|cuarto)\b|"
                       r"\bhabitacion (en|dentro de) (un |una |el |la |)(piso|casa|chalet|apartamento|vivienda|atico|duplex)\b|"
                       r"\b\d (chicas|chicos|chicas y chicos|chicos y chicas|personas|companeros|companeras|estudiantes)\b")


def is_room_listing(norm, price=None, page=None):
    """Aluga-se UM quarto (mesmo que o texto diga 'piso de 4 habitaciones' — é o tamanho do piso, não o anúncio)."""
    if page and ROOM_PAGE.search(page):
        return True
    if ROOM_TEXT.search(norm):
        return True
    if price and price <= 700 and re.search(r"\b(habitacion|cuarto|quarto|room)\b", norm) and \
            re.search(r"\b(compartid\w*|companer\w*|chicas?|chicos?|gastos incluidos|estudiantes?)\b", norm):
        return True
    return False


def classify_home(title, text, locs=None, area=None, hint=None, seller=None, strict_city=False, page=None):
    full = f"{title or ''}\n{text or ''}"
    norm = normalize(full)
    loc = detect_city(full, hint, strict_city)
    area = set(area or CITY_NAMES)
    # intenção
    nightly = bool(NIGHTLY.search(norm)) and not LONG.search(norm) and not re.search(r"\b(al mes|/mes|mensual|mes)\b", norm)
    if SALE.search(norm) and not OFFER.search(norm):
        intent = "venda"
    elif SEEK.search(norm) and not re.search(r"\b(alquilo|se alquila|alquilamos|disponible|libre|alugo|ofrezco|tengo una habitacion|flatmate|roommate|tenant|inquilin\w*|companer\w*)\b", norm):
        intent = "procura_casa"
    elif nightly:
        intent = "por_noite"
    elif JOB.search(norm) and not EXPLICIT_RENT.search(norm):
        intent = "indefinido"   # vaga de trabalho (vai para Serviços), não aluguel
    elif OFFER.search(norm) or (parse_price(full) and re.search(r"\b(habitacion|piso|apartamento|estudio|casa|chalet|quarto|room|flat|cuarto)\b", norm)):
        intent = "aluga"
    else:
        intent = "indefinido"
    term = "temporada" if (SEASON.search(norm) and not LONG.search(norm)) else "longa"
    # tipo
    rooms = parse_rooms(norm)
    if is_room_listing(norm, parse_price(full), page):
        cat = "home-quarto"     # rooms = quartos do piso (informação), o anúncio é de 1 quarto
    elif SINGLE_ROOM.search(norm) and not (rooms and re.search(r"\b(piso|apartamento|casa|chalet|vivienda) (de )?\d", norm)
                                           and not re.search(r"compartid|companer", norm)):
        cat = "home-quarto"
    elif STUDIO.search(norm):
        cat = "home-estudio"
    elif rooms:
        cat = f"home-{min(max(rooms, 1), 4)}"
    elif re.search(r"\b(piso|apartamento|casa|chalet|bungalow|adosado|duplex|atico|vivienda|apartamento|flat|house)\b", norm):
        cat = "home-outros"
    elif re.search(r"\b(habitacion|cuarto|quarto|room)\b", norm):
        cat = "home-quarto"
    else:
        cat = None
    return {
        "category_slug": cat, "subcategory_slug": None, "intent": intent,
        "intent_conf": 0.85 if intent == "aluga" else 0.6, "urgency": None,
        "location_name": loc, "in_area": loc in area,
        "language": "es", "class_conf": 0.8 if cat else 0.0, "class_method": "regras-home",
        "phones": extract_phones(full), "price": parse_price(full), "rooms": rooms, "matched_terms": [], "term": term,
        "agency": is_agency(full, seller),
    }


def city_of(location):
    return location if location in CITY_NAMES else None


# ---------------------------------------------------------------- páginas que o robô lê (portais)
WALLAPOP_SLUG = {"Madrid": "madrid", "Barcelona": "barcelona", "Valencia": "valencia", "Málaga": "malaga",
                 "Sevilla": "sevilla", "Alicante": "alicante", "Murcia": "murcia", "Zaragoza": "zaragoza",
                 "Granada": "granada", "Palma de Mallorca": "palma-de-mallorca"}


FOTOCASA_SLUG = {"Madrid": "madrid-capital", "Barcelona": "barcelona-capital", "Valencia": "valencia-capital",
                 "Málaga": "malaga-capital", "Sevilla": "sevilla-capital", "Murcia": "murcia-capital",
                 "Zaragoza": "zaragoza-capital", "Granada": "granada-capital", "Palma de Mallorca": "palma-de-mallorca"}
HABITACLIA_SLUG = {"Madrid": "madrid", "Barcelona": "barcelona", "Valencia": "valencia", "Málaga": "malaga",
                   "Sevilla": "sevilla", "Alicante": "alicante", "Murcia": "murcia", "Zaragoza": "zaragoza",
                   "Granada": "granada", "Palma de Mallorca": "palma_de_mallorca"}


def portal_pages(platforms=("idealista", "milanuncios", "wallapop", "fotocasa", "habitaclia")):
    """Lista de páginas (sempre ordenadas pelas mais novas). city = cidade da página; strict = a página é só daquela cidade;
    cities = cidades aceitas numa página de província (o robô só entra nos anúncios dessas cidades)."""
    pages = []
    if "idealista" in platforms:
        for n, prov, main, _, slug in CITIES:
            for kind in ("alquiler-habitacion", "alquiler-viviendas"):
                pages.append({"url": f"https://www.idealista.com/{kind}/{slug}/?ordenado-por=fecha-publicacion-desc",
                              "city": n, "strict": True})
    if "milanuncios" in platforms:
        for prov, ms in MILANUNCIOS_PROV.items():
            cities = [n for n, p, *_ in CITIES if p == prov]
            for kind in ("pisos-compartidos", "alquiler-de-pisos", "alquiler-de-casas"):
                pages.append({"url": f"https://www.milanuncios.com/{kind}-en-{ms}/?orden=date&vendedor=part",
                              "city": None, "strict": False, "cities": cities, "max_details": 15})
    # Fotocasa e Habitaclia: o contato é por chat (sem telefone). Não abre os anúncios (max_details 0):
    # só os cards sem link de imobiliária entram, em "Anuncios de terceros", com o link do anúncio.
    if "fotocasa" in platforms:
        for n, fs in FOTOCASA_SLUG.items():
            pages.append({"url": f"https://www.fotocasa.es/es/alquiler/viviendas/{fs}/todas-las-zonas/l?sortType=publicationDate",
                          "city": n, "strict": True, "max_details": 0})
    if "habitaclia" in platforms:
        for n, hs in HABITACLIA_SLUG.items():
            pages.append({"url": f"https://www.habitaclia.com/alquiler-{hs}.htm", "city": n, "strict": True, "max_details": 0})
    if "wallapop" in platforms:
        for n, ws in WALLAPOP_SLUG.items():
            for kind in ("alquilar-habitacion", "alquilar-piso"):
                pages.append({"url": f"https://es.wallapop.com/inmobiliaria/{kind}/{ws}", "city": n, "strict": False})
    return pages
