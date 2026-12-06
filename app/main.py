"""Aplicação web: API + painel. Rodar: python -m app.main"""
import contextlib

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import auth, clientes, config, db, seed
from .api import routes as api_routes
from .engine import ENGINE

WEB = config.BASE_DIR / "web"


def setup():
    db.init_schema()
    clientes.init_schema()
    seed.run()
    auth.ensure_admin()
    if not config.IS_HOME:
        install_home_service()


def install_home_service():
    """1ª vez nesta versão: cria o serviço do SERVIA Home (porta 8001) no servidor. Só roda como root, com systemd."""
    import os
    import shutil
    import subprocess
    from pathlib import Path
    if Path("/etc/systemd/system/serviia-home.service").exists() or not shutil.which("systemctl"):
        return
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        return
    try:
        p = subprocess.run(["bash", str(config.BASE_DIR / "scripts/post_update.sh")], capture_output=True, text=True, timeout=60)
        db.log("info", "sistema", "Instalação do SERVIA Home (porta 8001)", (p.stdout + p.stderr)[:500])
    except Exception as e:
        db.log("error", "sistema", "Falha ao instalar o SERVIA Home", repr(e))


@contextlib.asynccontextmanager
async def lifespan(app):
    setup()
    ENGINE.boot()
    if config.ENGINE_AUTOSTART:
        ENGINE.start()
    db.log("info", "sistema", "SERVIA Home iniciado" if config.IS_HOME else "SERVIIA iniciado")
    if config.IS_HOME:
        from . import home_recover
        home_recover.start()
        import threading
        from . import media
        threading.Thread(target=media.shrink_all, daemon=True).start()   # fotos antigas mais leves (uma vez)
        from . import backup
        db.set_setting("backup_running", False)
        backup.start()                     # backup completo todo dia às 6h (Espanha) + envio para o Drive
    yield
    ENGINE.shutdown()


def _page(name):
    """Página com ?v=<data do arquivo> nos .js/.css: depois de cada atualização o navegador pega a versão nova
    (sem isso, o celular/computador do cliente continuava com o arquivo antigo guardado)."""
    import re
    from starlette.responses import HTMLResponse
    html = (WEB / name).read_text(encoding="utf-8")

    def ver(m):
        f = WEB / m.group(2)
        v = int(f.stat().st_mtime) if f.exists() else 0
        return f'{m.group(1)}/static/{m.group(2)}?v={v}"'
    html = re.sub(r'(src="|href=")/static/([\w./-]+\.(?:js|css))"', ver, html)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


async def index(request):
    return _page("index.html")


async def home(request):
    return _page("home.html")


FAQ_ES = [
    ("¿Los anuncios son de particulares?", "Sí. Solo mostramos anuncios publicados por propietarios particulares. Los anuncios de inmobiliarias y agencias se descartan."),
    ("¿Cómo activo mi cuenta?", "Crea tu cuenta, elige tu plan y paga con Bizum, Wise o Revolut. Escríbenos por WhatsApp para confirmar el pago y activamos tu acceso en el momento."),
    ("¿Cada cuánto hay anuncios nuevos?", "Buscamos anuncios nuevos tres veces al día, todos los días. Con el plan de 1 mes recibes los nuevos una vez al día; con los planes de 2 y 3 meses, tres veces al día."),
    ("¿Todos los anuncios tienen teléfono?", "Sí. Solo publicamos anuncios con el teléfono del propietario, para que puedas llamar o escribir por WhatsApp directamente."),
    ("¿Hay que pagar comisión al propietario o a SERVIA Home?", "No pagas comisión de agencia. Solo pagas tu acceso a la plataforma; lo que acuerdes con el propietario es entre vosotros."),
]


def _eur(v):
    v = round(float(v), 2)
    return (f"{v:.2f}".rstrip("0").rstrip(".")).replace(".", ",")


async def cliente(request):
    """Página do cliente com os preços já escritos no HTML (para Google/ChatGPT lerem sem JavaScript)
    + dados estruturados (preços e perguntas frequentes). O JavaScript redesenha por cima, igual."""
    import html as H
    import json
    from urllib.parse import quote
    resp = _page("cliente.html")
    try:
        d = clientes.plans_data()
        pl = d["planes"]
        page = resp.body.decode("utf-8")
        cards = []
        for p in pl:
            m = "1 mes" if p["meses"] == 1 else f"{p['meses']} meses"
            wa = f"https://wa.me/{d['whatsapp']}?text=" + quote(f"Hola, quiero el plan de {m} de SERVIA Home ({_eur(p['precio'])} €). ¿Cómo hago el pago?")
            cards.append(
                f'<div class="plan {"top" if p["destacado"] else ""}">' + ('<div class="tag-top">Más elegido</div>' if p["destacado"] else "")
                + f'<h3>{m}</h3><div class="old">{_eur(p["sin_descuento"]) + " €" if p["descuento"] else ""}</div>'
                + f'<div class="pr">{_eur(p["precio"])}<small> €</small></div>'
                + f'<div class="pm">{_eur(p["por_mes"]) + " € al mes" if p["meses"] > 1 else "&nbsp;"}</div>'
                + f'<div class="save {"" if p["descuento"] else "none"}">{"Ahorras " + str(p["descuento"]) + " %" if p["descuento"] else ""}</div>'
                + "<ul><li>Anuncios de particulares</li><li>Teléfono del propietario</li><li>22 ciudades</li>"
                + f'<li>{"Anuncios nuevos 1 vez al día" if p["actualizaciones"] == 1 else "Anuncios nuevos 3 veces al día"}</li></ul>'
                + f'<a class="btn primary" target="_blank" rel="noopener" href="{H.escape(wa)}">Quiero este plan</a></div>')
        page = page.replace('<div class="plans" id="plans"></div>', '<div class="plans" id="plans">' + "".join(cards) + "</div>", 1)
        page = page.replace('<div class="pay-m" id="payMethods"></div>',
                            '<div class="pay-m" id="payMethods">' + "".join(f"<span>{H.escape(x)}</span>" for x in d["pagos"]) + "</div>", 1)
        mn = _eur(min(p["por_mes"] for p in pl))
        page = page.replace("desde <b>9 €/mes</b>", f"desde <b>{mn} €/mes</b>", 1)
        ld = [{
            "@context": "https://schema.org", "@type": "Service", "name": "SERVIA Home",
            "serviceType": "Anuncios de alquiler de particulares (sin agencia)", "url": "https://serviahome.com/",
            "areaServed": "España", "provider": {"@type": "Organization", "name": "SERVIA Home", "url": "https://serviahome.com/",
                                                  "email": "suporte@serviahome.com", "logo": "https://serviahome.com/static/img/assinatura-logo.png"},
            "description": "Pisos, estudios y habitaciones de particulares en 22 ciudades de España, con el teléfono del propietario. Sin comisiones de agencia.",
            "offers": [{"@type": "Offer", "name": "Plan " + ("1 mes" if p["meses"] == 1 else f"{p['meses']} meses"),
                        "price": f"{p['precio']:.2f}", "priceCurrency": "EUR", "url": "https://serviahome.com/#precios",
                        "description": f"Acceso de {p['meses']} mes(es), pago único, sin permanencia, IVA incluido"} for p in pl]},
            {"@context": "https://schema.org", "@type": "FAQPage",
             "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ_ES]}]
        head = ('<link rel="canonical" href="https://serviahome.com/">'
                + "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld))
        page = page.replace("</head>", head + "</head>", 1)
        from starlette.responses import HTMLResponse
        return HTMLResponse(page, headers={"Cache-Control": "no-cache"})
    except Exception as e:  # nunca derruba a página por causa disso
        db.log("warn", "site", f"pré-render dos preços falhou: {e}")
        return resp


async def sitemap(request):
    from starlette.responses import Response
    xml = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           '<url><loc>https://serviahome.com/</loc><changefreq>daily</changefreq><priority>1.0</priority></url></urlset>')
    return Response(xml, media_type="application/xml")


async def robots(request):
    from starlette.responses import PlainTextResponse
    return PlainTextResponse("User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\n\nSitemap: https://serviahome.com/sitemap.xml\n")


def _media_dir():
    d = config.BASE_DIR / "data" / "media"
    d.mkdir(parents=True, exist_ok=True)
    return d


if config.IS_HOME:
    # SERVIA Home: "/" é o painel do cliente; "/admin" é o seu painel de administrador
    PAGES = [Route("/", cliente), Route("/sitemap.xml", sitemap), Route("/robots.txt", robots), Route("/admin", index), Route("/admin/anuncios", home),
             Mount("/media", StaticFiles(directory=str(_media_dir()), check_dir=False), name="media")]
else:
    PAGES = [Route("/", index), Route("/home", home)]

app = Starlette(
    routes=clientes.routes + api_routes + PAGES + [Mount("/static", StaticFiles(directory=WEB), name="static")],
    middleware=[Middleware(CORSMiddleware, allow_origin_regex=r"chrome-extension://.*",
                           allow_methods=["*"], allow_headers=["*"])],
    lifespan=lifespan,
)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=config.HOST, port=config.PORT)
