"""Normalização de texto, URLs canônicas, telefones e similaridade."""
import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid",
            "gclid", "mibextid", "ref", "ref_src", "__cft__", "__tn__", "rdid", "share_url",
            "notif_id", "notif_t", "igshid", "si", "s"}
HOST_ALIASES = {"m.facebook.com": "www.facebook.com", "mbasic.facebook.com": "www.facebook.com",
                "web.facebook.com": "www.facebook.com", "facebook.com": "www.facebook.com",
                "es-es.facebook.com": "www.facebook.com", "old.reddit.com": "www.reddit.com",
                "reddit.com": "www.reddit.com", "es.wallapop.com": "es.wallapop.com",
                "milanuncios.com": "www.milanuncios.com", "m.milanuncios.com": "www.milanuncios.com"}


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize(text):
    """minúsculas, sem acentos, sem emojis/pontuação, espaços únicos."""
    if not text:
        return ""
    t = strip_accents(text.lower())
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"[^a-z0-9ñç@+ ]+", " ", t.replace("\n", " "))
    return re.sub(r"\s+", " ", t).strip()


def text_hash(text):
    n = normalize(text)
    return hashlib.sha1(n.encode()).hexdigest() if len(n) >= 20 else None


def canonical_url(url):
    if not url:
        return None
    try:
        p = urlsplit(url.strip())
    except ValueError:
        return url
    host = (p.hostname or "").lower()
    host = HOST_ALIASES.get(host, host)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=False) if k.lower() not in TRACKING]
    # Facebook: permalink de grupo /groups/<id>/posts/<pid> e /permalink/<pid> são o mesmo post
    path = re.sub(r"/+$", "", p.path) or "/"
    m = re.match(r"^/groups/([^/]+)/(?:posts|permalink)/(\d+)", path)
    if "facebook.com" in host and m:
        path = f"/groups/{m.group(1)}/posts/{m.group(2)}"
        q = []
    if "facebook.com" in host and path == "/permalink.php":
        q = [(k, v) for k, v in q if k in ("story_fbid", "id")]
    return urlunsplit(("https", host, path, urlencode(sorted(q)), ""))


PHONE_RE = re.compile(r"(?<!\d)(?:\+|00)?(?:34|351|55)?[\s.-]?(?:[6789]\d{2}|9\d)[\s.-]?\d{2,3}[\s.-]?\d{2,3}[\s.-]?\d{0,3}(?!\d)")


def extract_phones(text):
    out = []
    for m in PHONE_RE.finditer(text or ""):
        digits = re.sub(r"\D", "", m.group())
        if digits.startswith("00"):
            digits = digits[2:]
        if digits.startswith("34") and len(digits) == 11:
            digits = digits[2:]
        if len(digits) == 9 and digits[0] in "6789":
            out.append("+34" + digits)
        elif (digits.startswith("55") and len(digits) in (12, 13)) or (digits.startswith("351") and len(digits) == 12):
            out.append("+" + digits)
    return list(dict.fromkeys(out))


def shingles(text, k=3):
    w = normalize(text).split()
    if len(w) < k:
        return {" ".join(w)} if w else set()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similarity(t1, t2):
    """Similaridade combinada: trigramas de palavras + palavras soltas (robusta a pequenas edições)."""
    s1, s2 = shingles(t1), shingles(t2)
    w1, w2 = set(normalize(t1).split()), set(normalize(t2).split())
    return round(0.6 * jaccard(s1, s2) + 0.4 * jaccard(w1, w2), 3)


def contains_term(norm_text, term):
    term = normalize(term)
    if not term:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", norm_text) is not None
