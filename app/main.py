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
    yield
    ENGINE.shutdown()


async def index(request):
    return FileResponse(WEB / "index.html")


async def home(request):
    return FileResponse(WEB / "home.html")


async def cliente(request):
    return FileResponse(WEB / "cliente.html")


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
