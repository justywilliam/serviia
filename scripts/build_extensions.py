"""Gera as duas extensões a partir da pasta extension/:
  web/serviia-extensao.zip        → SERVIA (Serviços), ícone "S" verde, porta 8000
  web/serviia-home-extensao.zip   → SERVIA Home, ícone "SH" vermelho claro, porta 8001
Rodar: python scripts/build_extensions.py"""
import json
import shutil
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "extension"
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
RED = (229, 115, 115)          # vermelho fraco
RED_DARK = (192, 57, 57)


def icon(text, bg, size=128):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, size - 5, size - 5], radius=28, fill=bg + (255,))
    f = ImageFont.truetype(FONT, 60 if len(text) > 1 else 78)
    w, h = d.textbbox((0, 0), text, font=f)[2:]
    box = d.textbbox((0, 0), text, font=f)
    d.text(((size - (box[2] - box[0])) / 2 - box[0], (size - (box[3] - box[1])) / 2 - box[1]), text, font=f, fill="white")
    return im


def build_home(out_dir):
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(SRC, out_dir)
    m = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    m["name"] = "SERVIA Home — Coletor"
    m["description"] = "Lê portais de aluguel e grupos no navegador logado e envia os anúncios ao painel SERVIA Home."
    m["action"]["default_title"] = "SERVIA Home"
    if "cookies" not in m["permissions"]:
        m["permissions"].append("cookies")
    (out_dir / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    p = (out_dir / "popup.html").read_text(encoding="utf-8")
    p = (p.replace("<h1>SERVIIA</h1>", "<h1>SERVIA HOME</h1>")
          .replace("color:#0f6b5c", f"color:rgb{RED_DARK}")
          .replace("background:#0f6b5c;color:#fff;border-color:#0f6b5c", f"background:rgb{RED};color:#fff;border-color:rgb{RED}")
          .replace("http://IP-DO-SERVIDOR:8000", "http://77.216.194.38:8001"))
    (out_dir / "popup.html").write_text(p, encoding="utf-8")
    icon("SH", RED).save(out_dir / "icon.png")


def zipdir(folder, target, inner=True):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, (Path(folder.name) / f.relative_to(folder)) if inner else f.relative_to(folder))


if __name__ == "__main__":
    zipdir(SRC, ROOT / "web" / "serviia-extensao.zip", inner=False)
    tmp = ROOT / "build" / "serviia-home-extensao"
    build_home(tmp)
    zipdir(tmp, ROOT / "web" / "serviia-home-extensao.zip")
    shutil.rmtree(ROOT / "build")
    print("ok")
