"""Aplicação web: API + painel. Rodar: python -m app.main"""
import contextlib

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import auth, config, db, seed
from .api import routes as api_routes
from .engine import ENGINE

WEB = config.BASE_DIR / "web"


def setup():
    db.init_schema()
    seed.run()
    auth.ensure_admin()


@contextlib.asynccontextmanager
async def lifespan(app):
    setup()
    ENGINE.boot()
    if config.ENGINE_AUTOSTART:
        ENGINE.start()
    db.log("info", "sistema", "SERVIIA iniciado")
    yield
    ENGINE.shutdown()


async def index(request):
    return FileResponse(WEB / "index.html")


async def home(request):
    return FileResponse(WEB / "home.html")


app = Starlette(
    routes=api_routes + [Route("/", index), Route("/home", home), Mount("/static", StaticFiles(directory=WEB), name="static")],
    middleware=[Middleware(CORSMiddleware, allow_origin_regex=r"chrome-extension://.*",
                           allow_methods=["*"], allow_headers=["*"])],
    lifespan=lifespan,
)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=config.HOST, port=config.PORT)
