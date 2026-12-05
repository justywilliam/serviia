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
    if len(urls) <= n:
        return urls
    return random.sample(urls, n)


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


def _work(oid, urls):
    MEDIA.mkdir(parents=True, exist_ok=True)
    saved = []
    for i, u in enumerate(urls):
        ext = ".webp" if ".webp" in u.lower() else ".png" if ".png" in u.lower() else ".jpg"
        name = f"{oid}_{i}{ext}"
        if _download(u, MEDIA / name):
            saved.append(f"/media/{name}")
    db.update("opportunities", oid, {"images": saved})
    if urls and not saved:
        db.log("warn", "fotos", f"Não consegui baixar as fotos do anúncio {oid} ({_LAST_ERR[0]}): {urls[0][:120]}")


def save_images(oid, urls, wait=False):
    chosen = pick(urls)
    if not chosen:
        db.update("opportunities", oid, {"images": []})
        return
    if wait:
        _work(oid, chosen)
    else:
        threading.Thread(target=_work, args=(oid, chosen), daemon=True).start()
