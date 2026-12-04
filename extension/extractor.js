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

  function hoverLinks(root) {
    // o Facebook só preenche o link do post ao passar o mouse sobre a data
    root.querySelectorAll("a").forEach(a => {
      const h = a.getAttribute("href") || "";
      if (!/\/(posts|permalink)\//.test(h)) {
        ["mouseover", "mouseenter", "pointerover", "pointerenter", "focus"].forEach(t =>
          a.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : t === "focus" ? FocusEvent : MouseEvent)(t, {bubbles: true})));
      }
    });
  }

  function fbPost(post) {
    if (post.parentElement && post.parentElement.closest(SEL.article)) return null; // comentário dentro de post
    hoverLinks(post);
    const links = [...post.querySelectorAll("a[href]")];
    const perma = links.find(a => /\/groups\/[^/]+\/(posts|permalink)\/\d+|story_fbid=|\/posts\/pfbid/.test(a.href));
    const userLink = links.find(a => /\/groups\/[^/]+\/user\/\d+/.test(a.href));
    const msgEl = post.querySelector(SEL.message);
    let text = msgEl ? msgEl.innerText : "";
    if (!text) {
      const blocks = [...post.querySelectorAll('div[dir="auto"]')].map(d => d.innerText.trim()).filter(t => t.length > 15);
      text = blocks.sort((a, b) => b.length - a.length)[0] || "";
    }
    text = (text || "").replace(/\s*(…\s*)?(ver m[aá]s|see more|ver mais)\s*$/i, "").trim();
    if (!text || text.length < 10) return null;
    const authorA = post.querySelector(SEL.author);
    // cabeçalho do post (autor, "1 h", "Sexta, 4 de dezembro às 10:57"): o servidor tira a data daqui
    const full = (post.innerText || "").replace(/(Facebook\s*){2,}/g, " ");
    const header = full.split(text.slice(0, 20))[0].slice(0, 500);
    const timeA = perma || links.find(a => TIME_RE.test((a.innerText || a.getAttribute("aria-label") || "").trim()));
    const published = timeA ? (timeA.getAttribute("aria-label") || timeA.innerText || "").trim() : null;
    let pid = null;
    const m = perma && perma.href.match(/(?:posts|permalink)\/(\d+|pfbid\w+)|story_fbid=(\d+)/);
    if (m) pid = m[1] || m[2];
    const groupName = (document.querySelector("h1") || {}).innerText || document.title;
    return {
      platform: "facebook", platform_id: pid,
      url: perma ? perma.href : (userLink ? userLink.href.split("?")[0] : null),
      text, author_name: authorA ? authorA.innerText.trim() : null,
      author_url: authorA ? authorA.href.split("?")[0] : (userLink ? userLink.href.split("?")[0] : null),
      published: published && published.length < 80 && !/^facebook/i.test(published) ? published : null,
      header, group_name: groupName ? groupName.trim().slice(0, 120) : null,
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
      const uniq = new Map(); items.forEach(i => uniq.set(i.text.slice(0, 120), i));
      return [...uniq.values()];
    }
    return genericItems();
  }

  async function collect(opts = {}) {
    configure(opts);
    const rounds = opts.scroll_rounds ?? 8;
    const [dmin, dmax] = opts.delay_seconds || [4, 9];
    const all = new Map();
    let idle = 0;
    for (let i = 0; i <= rounds; i++) {
      expand(document);
      await sleep(rnd(900, 1600));
      let added = 0;
      for (const it of extract()) {
        const k = it.text.slice(0, 120);
        const prev = all.get(k);
        if (!prev) added++;
        // guarda a versão mais completa (com link do post e data)
        if (!prev || (!prev.platform_id && it.platform_id) || (!prev.published && it.published)) all.set(k, it);
      }
      idle = added ? 0 : idle + 1;
      if (idle >= 3) break;               // fim do feed: nada novo em 3 rolagens
      if (i < rounds) { window.scrollBy({top: window.innerHeight * rnd(0.8, 1.2), behavior: "smooth"}); await sleep(rnd(dmin, dmax) * 1000); }
    }
    // última passada: dá tempo do Facebook preencher os links
    await sleep(1500);
    for (const it of extract()) { const k = it.text.slice(0, 120); const prev = all.get(k); if (prev && !prev.platform_id && it.platform_id) all.set(k, it); }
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
