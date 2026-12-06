"""Fotos dos anúncios do SERVIA Home: escolhe 2 ao acaso entre as do anúncio, baixa para o servidor
(data/media) e grava os caminhos em opportunities.images. O download roda em segundo plano."""
import random
import threading
from pathlib import Path

import requests

from . import config, db

MEDIA = config.BASE_DIR / "data" / "media"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
MAX_BYTES = 4 * 1024 * 1024
_LAST_ERR = [""]


def pick(urls, n=2):
    """2 fotos diferentes, ao acaso (não sempre a 1ª e a 2ª)."""
    urls = [u for u in dict.fromkeys(urls or []) if isinstance(u, str) and u.startswith("http")]
    return random.sample(urls, min(n, len(urls)))


def _download(url, dest):
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": url.split("/", 3)[0] + "//" + url.split("/")[2] + "/"},
                         timeout=12, stream=True)
        if r.status_code != 200 or not (r.headers.get("content-type") or "").startswith("image"):
            _LAST_ERR[0] = f"{r.status_code} {r.headers.get('content-type')}"
            return False
        data = b""
        for chunk in r.iter_content(65536):
            data += chunk
            if len(data) > MAX_BYTES:
                return False
        if len(data) < 3000:          # ícone / imagem vazia
            return False
        dest.write_bytes(data)
        return True
    except Exception as e:
        _LAST_ERR[0] = str(e)[:100]
        return False


def _looks_blank(data):
    """Retângulo liso (esqueleto de carregamento, imagem vazia): quase sem variação de cor."""
    try:
        from io import BytesIO
        from PIL import Image, ImageStat
        im = Image.open(BytesIO(data)).convert("L").resize((40, 40))
        return ImageStat.Stat(im).stddev[0] < 8
    except Exception:
        return False


MAX_SIDE = 800


def shrink(data, fmt="JPEG"):
    """Foto mais leve para o site: no máximo 800 px no lado maior, JPEG qualidade 80."""
    try:
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(data))
        im = im.convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = BytesIO()
        if fmt == "WEBP":
            im.save(out, "WEBP", quality=80)
        else:
            im.save(out, "JPEG", quality=80, optimize=True, progressive=True)
        return out.getvalue()
    except Exception:
        return data


def shrink_all():
    """Uma vez: deixa leves as fotos já baixadas (mesmo nome de arquivo, o banco não muda)."""
    if db.get_setting("media_shrink_v1"):
        return
    n = 0
    for f in sorted(MEDIA.glob("*")) if MEDIA.exists() else []:
        try:
            if f.stat().st_size < 150 * 1024 or f.suffix.lower() == ".png":
                continue
            data = shrink(f.read_bytes(), "WEBP" if f.suffix.lower() == ".webp" else "JPEG")
            if len(data) < f.stat().st_size:
                f.write_bytes(data)
                n += 1
        except Exception:
            pass
    db.set_setting("media_shrink_v1", n or 1)


def _work(oid, urls, want=2):
    import hashlib
    MEDIA.mkdir(parents=True, exist_ok=True)
    saved, hashes = [], set()
    for u in urls[:8]:
        if len(saved) >= want:
            break
        name = f"{oid}_{len(saved)}.jpg"
        if not _download(u, MEDIA / name):
            continue
        data = (MEDIA / name).read_bytes()
        hsh = hashlib.md5(data).hexdigest()
        if hsh in hashes or _looks_blank(data):     # a mesma foto duas vezes / retângulo vazio
            (MEDIA / name).unlink(missing_ok=True)
            continue
        hashes.add(hsh)
        (MEDIA / name).write_bytes(shrink(data))
        saved.append(f"/media/{name}")
    db.update("opportunities", oid, {"images": saved})
    if urls and not saved:
        db.log("warn", "fotos", f"Não consegui baixar as fotos do anúncio {oid} ({_LAST_ERR[0]}): {urls[0][:120]}")


def save_images(oid, urls, wait=False):
    # ordem ao acaso: as 2 primeiras que derem certo (e forem diferentes) ficam
    chosen = pick(urls, n=8)
    if not chosen:
        db.update("opportunities", oid, {"images": []})
        return
    if wait:
        _work(oid, chosen)
    else:
        threading.Thread(target=_work, args=(oid, chosen), daemon=True).start()
