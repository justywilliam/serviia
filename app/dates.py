"""Datas: interpreta a data original da publicação (absoluta ou relativa, ES/PT/EN)
no fuso da Espanha e classifica a atualidade. Nunca inventa horário: se não sabe, diz que não sabe."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dateutil import parser as dparser

from . import config
from .textutil import strip_accents

TZ = ZoneInfo(config.TIMEZONE)

EXATA, APROX, DESCONHECIDA = "exata", "aproximada", "desconhecida"

MONTHS = {
    "ene": 1, "enero": 1, "jan": 1, "janeiro": 1, "january": 1,
    "feb": 2, "febrero": 2, "fev": 2, "fevereiro": 2, "february": 2,
    "mar": 3, "marzo": 3, "marco": 3, "march": 3,
    "abr": 4, "abril": 4, "apr": 4, "april": 4,
    "may": 5, "mayo": 5, "mai": 5, "maio": 5,
    "jun": 6, "junio": 6, "junho": 6, "june": 6,
    "jul": 7, "julio": 7, "julho": 7, "july": 7,
    "ago": 8, "agosto": 8, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "septiembre": 9, "set": 9, "setembro": 9, "september": 9,
    "oct": 10, "octubre": 10, "out": 10, "outubro": 10, "october": 10,
    "nov": 11, "noviembre": 11, "novembro": 11, "november": 11,
    "dic": 12, "diciembre": 12, "dez": 12, "dezembro": 12, "dec": 12, "december": 12,
}

UNITS = [  # (regex da unidade, segundos)
    (r"s|seg|segs|segundos?|sec|seconds?", 1),
    (r"m|min|mins|minutos?|minutes?", 60),
    (r"h|hr|hrs|horas?|hours?", 3600),
    (r"d|dias?|days?", 86400),
    (r"sem|semanas?|w|wk|weeks?", 604800),
    (r"mes|meses|mo|months?", 2592000),
    (r"a|ano|anos|y|yr|years?", 31536000),
]


def now_local():
    return datetime.now(TZ)


def to_utc_iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds") if dt else None


def parse_date(raw, now=None):
    """Retorna (datetime_utc | None, certeza)."""
    now = now or now_local()
    if raw is None or raw == "":
        return None, DESCONHECIDA
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo else raw.replace(tzinfo=TZ)
        return dt.astimezone(timezone.utc), EXATA
    if isinstance(raw, (int, float)) or (isinstance(raw, str) and re.fullmatch(r"\d{10,13}", raw.strip())):
        ts = float(raw)
        if ts > 1e12:
            ts /= 1000
        return datetime.fromtimestamp(ts, timezone.utc), EXATA

    s = strip_accents(str(raw).strip().lower())
    s = re.sub(r"\s+", " ", s)

    # ISO / RFC (feeds, APIs)
    if re.match(r"^\d{4}-\d{2}-\d{2}", s) or re.match(r"^[a-z]{3}, \d{1,2} [a-z]{3} \d{4}", s):
        try:
            dt = dparser.parse(str(raw))
            has_time = bool(re.search(r"\d{1,2}:\d{2}", str(raw)))
            if not dt.tzinfo:
                dt = dt.replace(tzinfo=TZ)
            return dt.astimezone(timezone.utc), EXATA if has_time else APROX
        except (ValueError, OverflowError):
            pass

    if s in ("ahora", "justo ahora", "agora", "agora mesmo", "just now", "now", "ahora mismo"):
        return now.astimezone(timezone.utc), EXATA

    # relativas: "hace 2 horas", "ha 3 dias", "2 h", "5 min", "3d", "2 hours ago"
    m = re.search(r"(?:hace|ha|faz|há)?\s*(\d+|un|una|uma|um|an|a)\s*(" +
                  "|".join(u for u, _ in UNITS) + r")\b\.?(?:\s*ago)?", s)
    if m and (s.startswith(("hace", "ha ", "faz", "há")) or "ago" in s or re.fullmatch(r"\d+\s*[a-z]{1,8}\.?", s)):
        n = m.group(1)
        n = 1 if n in ("un", "una", "uma", "um", "an", "a") else int(n)
        unit = m.group(2)
        secs = next(sec for pat, sec in UNITS if re.fullmatch(pat, unit))
        dt = now - timedelta(seconds=n * secs)
        cert = EXATA if secs < 3600 else APROX
        return dt.astimezone(timezone.utc), cert

    # hoje / ontem / anteontem (com ou sem hora)
    hm = re.search(r"(\d{1,2})[:h](\d{2})", s)
    for words, delta in ((("hoy", "hoje", "today"), 0), (("ayer", "ontem", "yesterday"), 1),
                         (("anteayer", "antes de ayer", "anteontem"), 2)):
        if any(re.search(r"\b" + w + r"\b", s) for w in words):
            if delta == 1 and re.search(r"\b(anteayer|anteontem)\b", s):
                continue
            base = (now - timedelta(days=delta))
            if hm:
                base = base.replace(hour=int(hm.group(1)), minute=int(hm.group(2)), second=0, microsecond=0)
                return base.astimezone(timezone.utc), EXATA
            base = base.replace(hour=12, minute=0, second=0, microsecond=0)
            return base.astimezone(timezone.utc), APROX

    # "3 de diciembre", "3 dic 2026", "3 de dezembro as 14:20"
    m = re.search(r"\b(\d{1,2})(?: de)? ([a-z]{3,10})\.?(?: de)?(?: (\d{4}))?", s)
    if m and m.group(2) in MONTHS:
        day, month = int(m.group(1)), MONTHS[m.group(2)]
        year = int(m.group(3)) if m.group(3) else now.year
        try:
            dt = datetime(year, month, day, tzinfo=TZ)
        except ValueError:
            return None, DESCONHECIDA
        if not m.group(3) and dt > now + timedelta(days=1):
            dt = dt.replace(year=year - 1)
        if hm:
            return dt.replace(hour=int(hm.group(1)), minute=int(hm.group(2))).astimezone(timezone.utc), EXATA
        return dt.replace(hour=12).astimezone(timezone.utc), APROX

    # dd/mm/aaaa
    m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        try:
            dt = datetime(y, mo, d, tzinfo=TZ)
            if hm:
                return dt.replace(hour=int(hm.group(1)), minute=int(hm.group(2))).astimezone(timezone.utc), EXATA
            return dt.replace(hour=12).astimezone(timezone.utc), APROX
        except ValueError:
            pass

    return None, DESCONHECIDA


def freshness(published_iso, certainty=None, now=None):
    """hoje | ontem | 2_dias | antiga | desconhecida (pela data LOCAL da Espanha)."""
    if not published_iso or certainty == DESCONHECIDA:
        return "desconhecida"
    now = now or now_local()
    dt = datetime.fromisoformat(published_iso).astimezone(TZ)
    days = (now.date() - dt.date()).days
    if days <= 0:
        return "hoje"
    if days == 1:
        return "ontem"
    if days == 2:
        return "2_dias"
    return "antiga"


def start_of_day_utc(days_ago=0, now=None):
    now = now or now_local()
    d = (now - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
    return d.astimezone(timezone.utc)
