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


async def cliente(request):
    return _page("cliente.html")


def _media_dir():
    d = config.BASE_DIR / "data" / "media"
    d.mkdir(parents=True, exist_ok=True)
    return d


if config.IS_HOME:
    # SERVIA Home: "/" é o painel do cliente; "/admin" é o seu painel de administrador
    PAGES = [Route("/", cliente), Route("/admin", index), Route("/admin/anuncios", home),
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
