"""Conectores implementados."""
import re
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from .. import config
from .base import Connector, NeedsCredentials, register


@register
class ExtensionConnector(Connector):
    """Facebook, Wallapop e outros sites lidos pela extensão do Chrome.
    Os dados chegam por POST /api/ingest; aqui não há busca ativa."""
    key = "extension"
    label = "Extensão Chrome"
    push_only = True

    def fetch(self):
        return []


@register
class RedditConnector(Connector):
    key = "reddit"
    label = "Reddit (JSON público)"

    def fetch(self):
        items = []
        for sub in self.cfg.get("subreddits", []):
            for url in (f"https://www.reddit.com/r/{sub}/new.json?limit=50",):
                data = self.get(url).json()
                for ch in data.get("data", {}).get("children", []):
                    d = ch["data"]
                    items.append({
                        "platform": "reddit", "platform_id": d.get("name"),
                        "url": "https://www.reddit.com" + d.get("permalink", ""),
                        "title": d.get("title"), "text": d.get("selftext", ""),
                        "author_name": d.get("author"),
                        "author_url": f"https://www.reddit.com/user/{d.get('author')}",
                        "published": d.get("created_utc"), "group_name": f"r/{sub}"})
                self.pause()
        return items


@register
class DuckDuckGoConnector(Connector):
    key = "search_ddg"
    label = "Buscador DuckDuckGo"

    def _real_url(self, href):
        if href.startswith("//"):
            href = "https:" + href
        q = parse_qs(urlparse(href).query)
        return q.get("uddg", [href])[0]

    def fetch(self):
        items = []
        sites = self.cfg.get("sites", [""])
        df = self.ctx.s.get("search_engine_freshness", "d")
        for i, term in enumerate(self.search_terms()):
            site = sites[i % len(sites)] if sites else ""
            q = f"{term} {site}".strip()
            html = self.get(f"https://html.duckduckgo.com/html/?q={quote_plus(q)}&kl=es-es&df={df}").text
            soup = BeautifulSoup(html, "lxml")
            for r in soup.select(".result"):
                a = r.select_one("a.result__a")
                if not a:
                    continue
                snip = r.select_one(".result__snippet")
                url = self._real_url(a.get("href", ""))
                items.append({"platform": urlparse(url).hostname or "web", "url": url,
                              "title": a.get_text(" ", strip=True),
                              "text": snip.get_text(" ", strip=True) if snip else "",
                              "published": None, "group_name": f"busca: {q}"})
            self.pause(2, 5)
        return items


@register
class RSSConnector(Connector):
    key = "rss"
    label = "RSS / Atom"

    def fetch(self):
        items = []
        for feed in self.cfg.get("feeds", []):
            soup = BeautifulSoup(self.get(feed).content, "xml")
            for e in soup.find_all(["item", "entry"]):
                link = e.find("link")
                href = (link.get("href") or link.text) if link else None
                date = e.find(["pubDate", "published", "updated", "dc:date"])
                desc = e.find(["description", "summary", "content"])
                gid = e.find(["guid", "id"])
                items.append({"platform": urlparse(feed).hostname,
                              "platform_id": gid.get_text(strip=True) if gid else None, "url": href,
                              "title": e.find("title").get_text(strip=True) if e.find("title") else "",
                              "text": BeautifulSoup(desc.get_text(), "lxml").get_text(" ", strip=True) if desc else "",
                              "published": date.get_text(strip=True) if date else None, "group_name": feed})
        return items


@register
class TelegramPublicConnector(Connector):
    key = "telegram_public"
    label = "Telegram — canais públicos"

    def fetch(self):
        items = []
        for ch in self.cfg.get("channels", []):
            ch = ch.lstrip("@").split("/")[-1]
            soup = BeautifulSoup(self.get(f"https://t.me/s/{ch}").text, "lxml")
            for m in soup.select(".tgme_widget_message"):
                post = m.get("data-post")
                txt = m.select_one(".tgme_widget_message_text")
                t = m.select_one("time")
                items.append({"platform": "telegram", "platform_id": post, "url": f"https://t.me/{post}",
                              "text": txt.get_text("\n", strip=True) if txt else "",
                              "author_name": ch, "author_url": f"https://t.me/{ch}",
                              "published": t.get("datetime") if t else None, "group_name": ch})
            self.pause()
        return items


@register
class HtmlGenericConnector(Connector):
    """Lê listas de anúncios de qualquer site com seletores CSS configurados no painel."""
    key = "html_generic"
    label = "HTML genérico (seletores)"

    def fetch(self):
        c = self.cfg
        if not c.get("urls"):
            raise NeedsCredentials("Configure 'urls' e os seletores no painel")
        items = []
        for url in c["urls"]:
            soup = BeautifulSoup(self.get(url).text, "lxml")
            for el in soup.select(c.get("item", "article")):
                def pick(sel, attr=None):
                    x = el.select_one(sel) if sel else None
                    if not x:
                        return None
                    return x.get(attr) if attr else x.get_text(" ", strip=True)
                link = pick(c.get("link", "a"), "href")
                date = pick(c.get("date"), "datetime") or pick(c.get("date"))
                items.append({"platform": urlparse(url).hostname, "url": urljoin(url, link) if link else url,
                              "title": pick(c.get("title", "h2")), "text": pick(c.get("text", "p")) or "",
                              "author_name": pick(c.get("author")) if c.get("author") else None,
                              "published": date, "location_hint": pick(c.get("location")) if c.get("location") else None,
                              "group_name": url})
            self.pause()
        return items


def _graph_token(cfg):
    tok = cfg.get("access_token") or config.META_ACCESS_TOKEN
    if not tok:
        raise NeedsCredentials("Token da Meta não configurado (opcional — o Facebook já é lido pela extensão)")
    return tok


@register
class FacebookGraphConnector(Connector):
    key = "facebook_graph"
    label = "Facebook Graph API (opcional)"

    def fetch(self):
        tok = _graph_token(self.cfg)
        items = []
        for gid in self.cfg.get("group_ids", []) + self.cfg.get("page_ids", []):
            r = self.get(f"https://graph.facebook.com/{config.META_GRAPH_VERSION}/{gid}/feed",
                         params={"access_token": tok, "limit": 50,
                                 "fields": "id,message,created_time,permalink_url,from"}).json()
            for p in r.get("data", []):
                fr = p.get("from") or {}
                items.append({"platform": "facebook", "platform_id": p["id"], "url": p.get("permalink_url"),
                              "text": p.get("message", ""), "author_name": fr.get("name"),
                              "author_url": f"https://www.facebook.com/{fr['id']}" if fr.get("id") else None,
                              "published": p.get("created_time"), "group_name": gid})
        return items


@register
class InstagramGraphConnector(Connector):
    key = "instagram_graph"
    label = "Instagram hashtags (opcional)"

    def fetch(self):
        tok = _graph_token(self.cfg)
        uid = self.cfg.get("ig_user_id")
        if not uid:
            raise NeedsCredentials("Informe ig_user_id (conta Business)")
        base = f"https://graph.facebook.com/{config.META_GRAPH_VERSION}"
        items = []
        for tag in self.cfg.get("hashtags", []):
            h = self.get(f"{base}/ig_hashtag_search", params={"user_id": uid, "q": tag, "access_token": tok}).json()
            for hid in [x["id"] for x in h.get("data", [])]:
                r = self.get(f"{base}/{hid}/recent_media", params={
                    "user_id": uid, "access_token": tok, "fields": "id,caption,permalink,timestamp"}).json()
                for m in r.get("data", []):
                    items.append({"platform": "instagram", "platform_id": m["id"], "url": m.get("permalink"),
                                  "text": m.get("caption", ""), "published": m.get("timestamp"),
                                  "group_name": f"#{tag}"})
        return items
