/* Injetado nas páginas. Expõe window.__serviia.collect(opts) e window.__serviia.fill(text).
   Lê o que está visível para a conta logada: rola o feed, expande "Ver más" e extrai os posts. */
(() => {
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

  const MONTHS = {jan:0,janeiro:0,ene:0,enero:0,january:0,fev:1,fevereiro:1,feb:1,febrero:1,february:1,mar:2,marco:2,"março":2,marzo:2,march:2,
    abr:3,abril:3,apr:3,april:3,mai:4,maio:4,may:4,mayo:4,jun:5,junho:5,junio:5,june:5,jul:6,julho:6,julio:6,july:6,ago:7,agosto:7,aug:7,august:7,
    set:8,setembro:8,sep:8,sept:8,septiembre:8,september:8,out:9,outubro:9,oct:9,octubre:9,october:9,nov:10,novembro:10,noviembre:10,november:10,
    dez:11,dezembro:11,dic:11,diciembre:11,dec:11,december:11};
  function headerDate(h) {
    // devolve o momento (ms) do post a partir do cabeçalho; null se não der para saber
    if (!h) return null;
    const t = h.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const now = Date.now();
    let m = t.match(/(\d{1,2}) de ([a-z]{3,10})(?: de (\d{4}))?(?:\s+(?:as|a las|at)\s+(\d{1,2}):(\d{2}))?/);
    if (m && MONTHS[m[2]] !== undefined) {
      const y = m[3] ? +m[3] : new Date().getFullYear();
      const d = new Date(y, MONTHS[m[2]], +m[1], m[4] ? +m[4] : 12, m[5] ? +m[5] : 0).getTime();
      return d > now + 86400000 ? new Date(y - 1, MONTHS[m[2]], +m[1]).getTime() : d;
    }
    m = t.match(/([a-z]{3,10}) (\d{1,2})(?:, (\d{4}))? at (\d{1,2}):(\d{2})/);
    if (m && MONTHS[m[1]] !== undefined) return new Date(m[3] ? +m[3] : new Date().getFullYear(), MONTHS[m[1]], +m[2], +m[4], +m[5]).getTime();
    if (/\b(ontem|ayer|yesterday)\b/.test(t)) return now - 86400000;
    if (/\b(agora|ahora|just now)\b/.test(t)) return now;
    m = t.match(/(?:ha|hace|faz)?\s*±?\s*(\d+|um|uma|un|una)\s*(minutos?|min|m|horas?|hrs?|h|dias?|d|semanas?|sem|w)\b/);
    if (m) {
      const n = /^\d+$/.test(m[1]) ? +m[1] : 1, u = m[2];
      const mult = /^(min|m|minuto)/.test(u) ? 60000 : /^h/.test(u) ? 3600000 : /^d/.test(u) ? 86400000 : 604800000;
      return now - n * mult;
    }
    return null;
  }

  function expand(root) {
    root.querySelectorAll('div[role="button"], span[role="button"]').forEach(b => {
      if (SEE_MORE.test((b.innerText || "").trim())) { try { b.click(); } catch {} }
    });
  }

  function closePopups() {
    // fecha cartões de perfil / menus que o Facebook tenha aberto por cima dos posts
    document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", code: "Escape", keyCode: 27, bubbles: true}));
    document.querySelectorAll('[role="dialog"] [aria-label="Fechar"], [role="dialog"] [aria-label="Cerrar"], [role="dialog"] [aria-label="Close"]')
      .forEach(b => { if (!b.closest('[role="dialog"][aria-modal="true"] form')) { try { b.click(); } catch {} } });
  }

  function fbPost(post) {
    if (post.parentElement && post.parentElement.closest(SEL.article)) return null; // comentário dentro de post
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
    // o Facebook descreve cada foto e transcreve o texto dela no "alt" ("imagem de texto que diz ...")
    const alts = [...post.querySelectorAll("img[alt]")].map(i => (i.getAttribute("alt") || "").trim())
      .filter(a => a.length > 25 && /(texto|text|dice|diz|says|que diz|que dice)/i.test(a))
      .map(a => a.replace(/^.*?(que diz|que dice|that says|dice|diz)\s*/i, "").replace(/^["'“]|["'”]$/g, ""));
    if (alts.length) text = (text ? text + "\n" : "") + "[texto da imagem] " + [...new Set(alts)].join(" | ");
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
      // link: do post; se não tiver, da pessoa no grupo; se não, do perfil/página de quem publicou
      url: perma ? perma.href : (userLink ? userLink.href.split("?")[0] : (authorA && authorA.href ? authorA.href.split("?")[0] : null)),
      text, author_name: authorA ? authorA.innerText.trim() : null,
      author_url: authorA ? authorA.href.split("?")[0] : (userLink ? userLink.href.split("?")[0] : null),
      published: published && published.length < 80 && !/^facebook/i.test(published) ? published : null,
      header, group_name: groupName ? groupName.trim().slice(0, 120) : null,
      _ts: headerDate(header) || headerDate(published),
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

  async function waitMore(prevHeight, maxMs) {
    // espera o Facebook carregar mais posts (a página cresce / o "carregando" some)
    const t0 = Date.now();
    while (Date.now() - t0 < maxMs) {
      await sleep(700);
      const loading = document.querySelector('[role="progressbar"], [aria-busy="true"]');
      if (document.documentElement.scrollHeight > prevHeight + 200 && !loading) return true;
    }
    return document.documentElement.scrollHeight > prevHeight + 200;
  }

  async function collect(opts = {}) {
    // Rola o grupo inteiro até passar da data-limite (opts.cutoff) ou o grupo acabar de verdade.
    configure(opts);
    const maxRounds = opts.max_rounds ?? opts.scroll_rounds ?? 8;
    const cutoff = opts.cutoff || 0;
    const [dmin, dmax] = opts.delay_seconds || [4, 9];
    const all = new Map();
    let dry = 0, oldStreak = 0;
    window.scrollTo(0, 0);
    window.__serviiaStop = false;
    for (let i = 0; i <= maxRounds; i++) {
      expand(document);
      await sleep(rnd(800, 1400));
      let added = 0;
      for (const it of extract()) {
        const k = it.text.slice(0, 120);
        const prev = all.get(k);
        if (!prev) {
          added++;
          if (cutoff && it._ts && it._ts < cutoff) oldStreak++; else if (it._ts) oldStreak = 0;
        }
        if (!prev || (!prev.platform_id && it.platform_id) || (!prev.published && it.published)) all.set(k, it);
      }
      if (window.__serviiaStop) break;          // Pausar/Parar: entrega o que já leu
      if (cutoff && oldStreak >= 5) break;      // passou dos dias pedidos (5 posts velhos seguidos)
      if (i >= maxRounds) break;
      // desce como a tecla Page Down (~80% da tela) e lê de novo; nunca pula para o fim
      closePopups();
      const atBottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 80;
      if (!atBottom) {
        dry = 0;
        window.scrollBy({top: Math.round(window.innerHeight * rnd(0.75, 0.85)), behavior: "smooth"});
        await sleep(rnd(dmin, dmax) * 1000);
      } else {
        // chegou ao fim do que carregou: espera o Facebook/site trazer mais
        const grew = await waitMore(document.documentElement.scrollHeight, 9000);
        dry = grew ? 0 : dry + 1;
        if (dry >= 4) break;                  // fim de verdade: 4 esperas longas sem carregar nada
        if (!grew) { window.scrollBy({top: -Math.round(window.innerHeight * 0.4), behavior: "smooth"}); await sleep(1200);
                     window.scrollBy({top: Math.round(window.innerHeight * 0.4), behavior: "smooth"}); await sleep(rnd(dmin, dmax) * 1000); }
      }
    }
    await sleep(1500);
    for (const it of extract()) { const k = it.text.slice(0, 120); const prev = all.get(k); if (prev && !prev.platform_id && it.platform_id) all.set(k, it); }
    return [...all.values()].filter(it => !cutoff || !it._ts || it._ts >= cutoff - 3600000);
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

  async function whatsapp(groups, opts = {}) {
    // Lê grupos do WhatsApp Web pelo nome. Cada mensagem vira um item (autor = nome/telefone de quem postou).
    const [dmin, dmax] = opts.delay_seconds || [3, 6];
    const out = [];
    for (const name of groups || []) {
      const search = document.querySelector('div[contenteditable="true"][data-tab="3"]') ||
                     document.querySelector('[aria-label*="Pesquisar"], [aria-label*="Buscar"], [aria-label*="Search"]');
      if (!search) break;
      search.focus(); document.execCommand("selectAll", false); document.execCommand("insertText", false, name);
      await sleep(2500);
      const chat = [...document.querySelectorAll("span[title]")].find(e => e.getAttribute("title").trim().toLowerCase() === name.trim().toLowerCase());
      if (!chat) continue;
      chat.dispatchEvent(new MouseEvent("mousedown", {bubbles: true})); chat.click();
      await sleep(rnd(3000, 5000));
      const pane = document.querySelector('[data-testid="conversation-panel-messages"]') || document.querySelector("#main [tabindex='-1']");
      for (let i = 0; i < 4 && pane; i++) { pane.scrollTop = 0; await sleep(rnd(dmin, dmax) * 600); }
      document.querySelectorAll("#main [data-pre-plain-text]").forEach(m => {
        const pre = m.getAttribute("data-pre-plain-text") || "";           // "[10:57, 04/12/2026] +34 612 34 56 78: "
        const mm = pre.match(/\[(\d{1,2}:\d{2}),\s*([\d/.-]+)\]\s*(.*?):\s*$/);
        const text = (m.querySelector("span.selectable-text") || m).innerText.trim();
        if (!text || text.length < 15) return;
        out.push({platform: "whatsapp", url: "https://web.whatsapp.com/", text,
                  author_name: mm ? mm[3] : null, published: mm ? `${mm[2]} ${mm[1]}` : null,
                  group_name: name, header: pre});
      });
    }
    return out;
  }

  window.__serviia = {collect, extract, fill, whatsapp};
})();
