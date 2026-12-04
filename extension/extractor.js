/* Injetado nas páginas. Expõe window.__serviia.collect(opts) e window.__serviia.fill(text).
   Lê o que está visível para a conta logada: rola o feed, expande "Ver más" e extrai os posts. */
(() => {
  if (window.__serviia) return;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const rnd = (a, b) => a + Math.random() * (b - a);
  let SEE_MORE = /^(ver m[aá]s|see more|ver mais|mostrar m[aá]s)$/i;
  let SEL = {article: '[role="article"]', message: '[data-ad-preview="message"], [data-ad-comet-preview="message"]',
             author: "h2 a, h3 a, h4 a, strong a", generic: "article, [class*='ad-card'], [class*='AdCard'], li[class*='item'], div[class*='card']"};
  function configure(o) {
    if (o && o.selectors) {
      SEL = Object.assign({}, SEL, o.selectors);
      if (o.selectors.see_more) SEE_MORE = new RegExp(o.selectors.see_more, "i");
    }
  }
  const TIME_RE = /^(\d+\s?(min|m|h|hr|hrs|d|sem|w|s)\.?|ahora|just now|agora|ayer.*|ontem.*|yesterday.*|hoy.*|hoje.*|\d{1,2}\s(de\s)?[a-zç]{3,10}\.?(\s(de\s)?\d{4})?(\sa\s(las\s)?\d{1,2}:\d{2})?)$/i;

  function expand(root) {
    root.querySelectorAll('div[role="button"], span[role="button"]').forEach(b => {
      if (SEE_MORE.test((b.innerText || "").trim())) { try { b.click(); } catch {} }
    });
  }

  function hoverLinks(article) {
    // O Facebook só preenche o href do link da data ao passar o mouse
    article.querySelectorAll("a").forEach(a => {
      const h = a.getAttribute("href") || "";
      if (h === "#" || h.includes("__cft__")) a.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
    });
  }

  function fbPost(article) {
    if (article.parentElement && article.parentElement.closest('[role="article"]')) return null; // comentário
    hoverLinks(article);
    const links = [...article.querySelectorAll("a[href]")];
    const perma = links.find(a => /\/groups\/[^/]+\/(posts|permalink)\/\d+|\/permalink\.php\?|story_fbid=|\/posts\/[\w]+/.test(a.href));
    const timeA = perma || links.find(a => TIME_RE.test((a.innerText || a.getAttribute("aria-label") || "").trim()));
    let pid = null;
    const m = perma && perma.href.match(/(?:posts|permalink)\/(\d+)|story_fbid=(\d+)/);
    if (m) pid = m[1] || m[2];
    const msgEl = article.querySelector(SEL.message);
    let text = msgEl ? msgEl.innerText : "";
    if (!text) {
      const blocks = [...article.querySelectorAll('div[dir="auto"]')].map(d => d.innerText.trim()).filter(t => t.length > 25);
      text = blocks.sort((a, b) => b.length - a.length)[0] || "";
    }
    const authorA = article.querySelector(SEL.author);
    const published = timeA ? (timeA.getAttribute("aria-label") || timeA.innerText || "").trim() : null;
    text = (text || "").replace(/\s*(…\s*)?(ver m[aá]s|see more|ver mais)\s*$/i, "").trim();
    if (!text || text.length < 15) return null;
    const groupName = (document.querySelector('h1') || {}).innerText || document.title;
    return {
      platform: "facebook", platform_id: pid,
      url: perma ? perma.href : location.href,
      text: text.trim(), author_name: authorA ? authorA.innerText.trim() : null,
      author_url: authorA ? authorA.href.split("?")[0] : null,
      published: published && published.length < 60 ? published : null,
      group_name: groupName ? groupName.trim().slice(0, 120) : null,
    };
  }

  function genericItems() {
    // Outros sites: blocos de anúncio (article, li, cards) com texto suficiente
    const nodes = [...document.querySelectorAll(SEL.generic)];
    const seen = new Set(); const out = [];
    for (const n of nodes) {
      const t = (n.innerText || "").trim();
      if (t.length < 30 || t.length > 3000 || seen.has(t)) continue;
      seen.add(t);
      const a = n.querySelector("a[href]");
      const time = n.querySelector("time");
      out.push({platform: location.hostname.replace(/^www\./, ""), url: a ? a.href : location.href,
        title: (n.querySelector("h1,h2,h3") || {}).innerText || "", text: t,
        published: time ? (time.getAttribute("datetime") || time.innerText) : null, group_name: document.title});
    }
    return out;
  }

  function extract() {
    if (location.hostname.includes("facebook.com")) {
      const arts = [...document.querySelectorAll(SEL.article)];
      const items = arts.map(fbPost).filter(Boolean);
      const uniq = new Map(); items.forEach(i => uniq.set(i.platform_id || i.text.slice(0, 120), i));
      return [...uniq.values()];
    }
    return genericItems();
  }

  async function collect(opts = {}) {
    configure(opts);
    const rounds = opts.scroll_rounds ?? 8;
    const [dmin, dmax] = opts.delay_seconds || [4, 9];
    const all = new Map();
    for (let i = 0; i <= rounds; i++) {
      expand(document);
      await sleep(rnd(800, 1600));
      for (const it of extract()) all.set(it.platform_id || it.url + it.text.slice(0, 80), it);
      if (i < rounds) { window.scrollBy({top: window.innerHeight * rnd(0.7, 1.1), behavior: "smooth"}); await sleep(rnd(dmin, dmax) * 1000); }
    }
    return [...all.values()];
  }

  async function fill(text) {
    // Abre o campo "Escribe algo..." do grupo e coloca o texto. A publicação é confirmada pelo usuário.
    const opener = [...document.querySelectorAll('div[role="button"], span')].find(e =>
      /^(escribe algo|write something|escreva algo|crear publicaci[oó]n|criar publica[cç][aã]o|create post)/i.test((e.innerText || "").trim()));
    if (!opener) return {ok: false, error: "campo de publicação não encontrado"};
    opener.click(); await sleep(2500);
    const box = document.querySelector('div[role="dialog"] div[contenteditable="true"][role="textbox"]') ||
                document.querySelector('div[contenteditable="true"][role="textbox"]');
    if (!box) return {ok: false, error: "caixa de texto não abriu"};
    box.focus();
    document.execCommand("insertText", false, text);
    return {ok: true};
  }

  window.__serviia = {collect, extract, fill};
})();
