"""Base dos conectores. Cada fonte tem o seu; um conector que falha não derruba os outros."""
import random
import time

import requests

from .. import config, db

REGISTRY = {}


def register(cls):
    REGISTRY[cls.key] = cls
    return cls


class NeedsCredentials(Exception):
    """A fonte precisa de credenciais para funcionar."""


class Connector:
    key = "base"
    label = "Base"
    push_only = False          # True = recebe dados de fora (extensão), não busca sozinho

    def __init__(self, source, ctx):
        self.source = source
        self.cfg = db.jload(source.get("config"), {}) or {}
        self.ctx = ctx
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.USER_AGENT,
                                     "Accept-Language": "es-ES,es;q=0.9,pt;q=0.8,en;q=0.7"})

    def get(self, url, **kw):
        kw.setdefault("timeout", 25)
        r = self.session.get(url, **kw)
        r.raise_for_status()
        return r

    def pause(self, a=1.0, b=2.5):
        time.sleep(random.uniform(a, b))

    def search_terms(self, limit=None):
        """Termos de busca gerados das categorias ativas (ES/PT/EN) x localidades prioritárias."""
        cats = [c for c in self.ctx.cats if not c["parent_slug"]]
        locs = sorted([l for l in self.ctx.locs if l["kind"] in ("municipio", "provincia")],
                      key=lambda l: -l["priority"])
        seekers = ["busco", "necesito", "se busca"]
        terms = []
        for c in sorted(cats, key=lambda c: -c["priority"]):
            kws = [k for k in c["keywords"] if len(k) > 4][:3]
            for kw in kws:
                for loc in locs[:3]:
                    terms.append(f"{random.choice(seekers)} {kw} {loc['name']}")
        random.shuffle(terms)
        limit = limit or int(self.ctx.s.get("search_queries_per_run", 12))
        return terms[:limit]

    def fetch(self):
        """Retorna lista de dicts: platform, platform_id, url, title, text, author_name,
        author_url, published, location_hint, group_name."""
        raise NotImplementedError
