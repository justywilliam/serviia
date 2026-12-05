"""Configuração de ambiente (só o que é de infraestrutura).
Parâmetros operacionais (intervalos, fontes, categorias...) ficam no banco e são editados pelo painel."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

def _load_env():
    env = BASE_DIR / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

_load_env()

# sqlite:///caminho.db  ou  postgresql://usuario:senha@host:5432/serviia
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'serviia.db'}")
SECRET_KEY = os.getenv("SECRET_KEY", "troque-esta-chave")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
TIMEZONE = os.getenv("TIMEZONE", "Europe/Madrid")
ENGINE_AUTOSTART = os.getenv("ENGINE_AUTOSTART", "0") == "1"

# Qual robô este processo é: "servicos" (SERVIA Serviços, porta 8000) ou "home" (SERVIA Home, porta 8001).
# Os dois rodam no mesmo servidor, com o mesmo código, mas cada um com seu banco e suas configurações.
APP_MODE = os.getenv("APP_MODE", "servicos").strip().lower()
IS_HOME = APP_MODE == "home"

# IA (opcional). Sem chave, a classificação usa só regras.
AI_PROVIDER = os.getenv("AI_PROVIDER", "")          # "openai" | "anthropic" | ""
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "")
AI_BASE_URL = os.getenv("AI_BASE_URL", "")          # para provedores compatíveis com OpenAI

# Meta (Facebook / Instagram) — preenchido quando o cliente tiver autorização
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v21.0")

USER_AGENT = os.getenv("USER_AGENT", "SERVIIA/0.1 (+contato do administrador)")
