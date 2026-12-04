"""SERVIIA Home — classificação de anúncios de ALUGUEL (quem está alugando quarto, estudio, piso ou casa).
Entra: quem oferece para alugar (particular ou imobiliária). Fica fora: quem procura casa, venda, temporada turística."""
import re

from .textutil import contains_term, extract_phones, normalize

# quem está ALUGANDO (ES / PT / EN)
OFFER = re.compile(
    r"\b(alquilo|alquilamos|se alquila|se alquilan|en alquiler|para alquilar|alquiler de (habitacion|piso|apartamento|estudio|casa)|"
    r"disponible|disponibles|queda libre|quedan libres|habitacion libre|libre a partir|libre desde|entrada inmediata|"
    r"se busca (companero|companera|chica|chico|persona) (de piso|para compartir|para (la )?habitacion)|"
    r"busco (companero|companera|chica|chico|persona) (de piso|para compartir|para (la )?habitacion)|buscamos (companero|companera)|"
    r"se renta|rento|traspaso habitacion|"
    r"alugo|aluga se|alugase|aluguel de quarto|quarto disponivel|quartos disponiveis|"
    r"for rent|to rent|to let|room available|rooms available|available now|available from|long term rental)\b")
# quem PROCURA casa (não interessa)
SEEK = re.compile(
    r"\b(busco|buscamos|buscando|necesito|necesitamos|estoy buscando|estamos buscando) (una |un |)(habitacion|piso|casa|estudio|"
    r"apartamento|alquiler|vivienda|cuarto|algo)|\b(alguien (alquila|sabe de|conoce)|se busca (piso|habitacion|casa|estudio))|"
    r"\b(procuro|procuramos|preciso de) (um |uma |)(quarto|casa|apartamento|kitnet)|"
    r"\b(looking for|need|searching for) (a |an |)(room|flat|apartment|house|studio)")
SALE = re.compile(r"\b(se vende|vendo (piso|casa|apartamento|chalet|estudio)|en venta|venta de (piso|casa)|precio de venta|"
                  r"hipoteca|compro piso|inversion|rentabilidad)\b")
HOLIDAY = re.compile(r"\b(por noche|la noche|noche|vacacional|vacaciones|semana santa|airbnb|booking|por dias|fin de semana)\b")

ROOM_WORDS = r"(habitaciones|habitacion|hab|dormitorios|dormitorio|dorm|quartos|quarto|bedrooms|bedroom|rooms|room)"
N_ROOMS = re.compile(r"\b(\d)\s?" + ROOM_WORDS + r"\b")
WORD_NUM = {"una": 1, "un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "um": 1, "uma": 1, "dois": 2,
            "duas": 2, "tres_pt": 3, "quatro": 4, "one": 1, "two": 2, "three": 3, "four": 4}
W_ROOMS = re.compile(r"\b(una|un|uno|dos|tres|cuatro|cinco|um|uma|dois|duas|quatro|one|two|three|four)\s" + ROOM_WORDS + r"\b")
SINGLE_ROOM = re.compile(r"\b(alquilo|se alquila|alquilamos|disponible|libre|ofrezco|alugo|aluga se|room|quarto) (una |um |uma |a |)"
                         r"(habitacion|cuarto|quarto|room)\b|\b(habitacion|quarto|room) (doble|individual|privada|en piso compartido|"
                         r"disponible|libre|amueblada|exterior|interior|para chica|para chico|para estudiante)|"
                         r"\b(piso compartido|compartir piso|compartido|companero de piso|companera de piso|flatshare|shared flat)\b")
STUDIO = re.compile(r"\b(estudio|studio|loft|kitnet|apartamento de 1 ambiente)\b")
PRICE = re.compile(r"(\d{2,4}(?:[.,]\d{3})?)\s?(€|eur\b|euros\b)\s?(/\s?mes|al mes|mensuales|mes|/month|per month|por mes)?", re.I)

CATEGORIES = [  # slug, nome
    ("home-quarto", "Quartos (habitaciones)"),
    ("home-estudio", "Estúdios"),
    ("home-1", "1 quarto"),
    ("home-2", "2 quartos"),
    ("home-3", "3 quartos"),
    ("home-4", "4 quartos ou mais"),
    ("home-outros", "Piso / casa (nº de quartos não informado)"),
]

# área do teste: Alicante + pueblos até ~10 km, Elche e Torrevieja
DEFAULT_AREA = ["Alicante", "Playa de San Juan", "San Vicente del Raspeig", "San Juan de Alicante", "Mutxamel", "El Campello",
                "El Altet", "Villafranqueza", "Isla de Tabarca", "Bacarot", "El Moralet", "La Alcoraya", "El Palamó",
                "Centro", "Benalúa", "Carolinas", "San Blas", "Florida", "Babel", "Altozano", "Garbinet", "Vistahermosa",
                "Albufereta", "Cabo de las Huertas", "Ensanche Diputación", "Juan XXIII", "Virgen del Remedio", "Rabasa",
                "San Gabriel", "Pla del Bon Repós", "Tómbola",
                "Elche", "Torrellano", "Arenales del Sol", "La Marina (Elche)", "Torrevieja", "Los Balcones"]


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


def classify_home(title, text, locs, area=None):
    full = f"{title or ''}\n{text or ''}"
    norm = normalize(full)
    area = set(area or DEFAULT_AREA)
    # localidade
    loc = None
    for l in sorted(locs, key=lambda x: -len(x["name"])):
        for alias in [l["name"]] + (l.get("aliases") or []):
            if contains_term(norm, alias):
                if not loc or (l["kind"] == "bairro"):
                    loc = l["name"]
                break
    # intenção
    if SALE.search(norm) and not OFFER.search(norm):
        intent = "venda"
    elif SEEK.search(norm) and not re.search(r"\b(alquilo|se alquila|alquilamos|disponible|libre|alugo)\b", norm):
        intent = "procura_casa"
    elif HOLIDAY.search(norm) and not re.search(r"\b(larga temporada|larga estancia|long term|todo el ano|anual)\b", norm):
        intent = "temporada"
    elif OFFER.search(norm) or (parse_price(full) and re.search(r"\b(habitacion|piso|apartamento|estudio|casa|chalet|quarto|room|flat)\b", norm)):
        intent = "aluga"
    else:
        intent = "indefinido"
    # tipo
    rooms = parse_rooms(norm)
    if SINGLE_ROOM.search(norm) and not (rooms and re.search(r"\b(piso|apartamento|casa|chalet|vivienda) (de )?\d", norm)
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
        "location_name": loc, "in_area": (loc is None) or (loc in area),
        "language": "es", "class_conf": 0.8 if cat else 0.0, "class_method": "regras-home",
        "phones": extract_phones(full), "price": parse_price(full), "rooms": rooms, "matched_terms": [],
    }
