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
      images: [...post.querySelectorAll("img")].filter(i => /fbcdn|scontent/.test(i.currentSrc || i.src || "") &&
        (i.naturalWidth || +i.getAttribute("width") || 0) >= 200 && !(i.closest("svg"))).map(i => i.currentSrc || i.src).filter((u, k, a) => a.indexOf(u) === k).slice(0, 12),
      _ts: headerDate(header) || headerDate(published),
    };
  }

  // Link do ANÚNCIO (nunca da agência, da foto ou da lista) em cada portal
  const AD_LINK = [
    /idealista\.com\/(?:[a-z]{2}\/)?inmueble\/\d+/, /fotocasa\.es\/(?:[a-z]{2}\/)?(?:alquiler|rent)\/.+\/\d+\/d/, /milanuncios\.com\/[^?#]+-\d+\.htm/,
    /wallapop\.com\/item\//, /habitaclia\.com\/[^?#]*-i\d+/, /habitaclia\.com\/alquiler\/.+\/d$/, /pisos\.com\/alquilar\/[^?#]+\d/,
    /enalquiler\.com\/[^?#]*\d{4,}/, /spotahome\.com\/[^?#]*\/\d{4,}/, /rentyournest\.com\/[^?#]*(propiedad|property|anuncio)/];
  // Idealista mostra o anúncio traduzido (/pt/, /en/...) conforme o idioma do navegador: sempre usa o original (espanhol)
  function esUrl(h) { return (h || "").replace(/(idealista\.com)\/(?:pt|en|ca|fr|de|it|da|fi|no|nl|pl|ro|ru|sv|el|zh|uk)\//, "$1/"); }
  function normUrl(h) {
    try { const u = new URL(esUrl(h)); return (u.hostname.replace(/^(www|es)\./, "") + u.pathname.replace(/\/+$/, "")).toLowerCase(); }
    catch { return (h || "").toLowerCase(); }
  }
  function adLink(n) {
    const hrefs = [...n.querySelectorAll("a[href]")].map(a => a.href.split("#")[0]);
    if (n.matches && n.matches("a[href]")) hrefs.unshift(n.href.split("#")[0]);
    const h = hrefs.find(h => AD_LINK.some(r => r.test(h))) || null;
    return h ? esUrl(h) : null;
  }
  // particular x profissional, pelo que o próprio site mostra
  function sellerOf(n) {
    if (n.querySelector('.logo-branding, [class*="logo-branding"], [class*="agency-logo" i], [class*="AgencyLogo"], a[href*="/inmobiliaria/"], a[href*="/inmobiliarias/"], a[href*="/agencia/"]')) return "profesional";
    const t = (n.innerText || "");
    if (/\bProfesional\b/.test(t)) return "profesional";
    if (/\bParticular\b/.test(t)) return "particular";
    if (/[?&]vendedor=part\b/.test(location.search)) return "particular";
    return null;
  }

  // fotos do imóvel: só imagens grandes do anúncio (nada de logo, ícone, mapa ou avatar); depois o servidor escolhe 2 ao acaso
  function photoKey(u) {
    try { const p = new URL(u).pathname.split("/").filter(Boolean); return (p.pop() || u).replace(/\.(jpe?g|webp|png|avif|gif)$/i, "").replace(/[_-](\d{2,4}x\d{2,4}|small|medium|large|thumb|w\d+)$/i, ""); }
    catch { return u; }
  }
  // idealista: a galeria inteira está no HTML da página (só 1-2 fotos ficam carregadas na tela)
  function idealistaPhotos(doc) {
    try {
      const html = doc.documentElement.innerHTML;
      const re = /img\d?\.idealista\.com\/blur\/(WEB_DETAIL[A-Za-z0-9_\-]*)\/0\/id\.pro\.es\.image\.master\/[0-9a-f]{2}\/[0-9a-f]{2}\/[0-9a-f]{2}\/(\d+)\.(?:jpe?g|webp)/g;
      const by = new Map(); let m;
      while ((m = re.exec(html))) { if (!by.has(m[2]) || m[1] === "WEB_DETAIL") by.set(m[2], "https://" + m[0]); }
      return [...by.values()].slice(0, 20);
    } catch { return []; }
  }
  function photosIn(root) {
    const urls = []; const seenKeys = new Set();
    for (const img of root.querySelectorAll("img, source")) {
      let src = img.currentSrc || img.getAttribute("src") || img.getAttribute("data-src") || img.getAttribute("data-ondemand-img") || "";
      if (!src && img.getAttribute("srcset")) src = img.getAttribute("srcset").split(",").pop().trim().split(" ")[0];
      if (!src || src.startsWith("data:") || /\.svg(\?|$)/i.test(src)) continue;
      const alt = (img.getAttribute("alt") || "").toLowerCase();
      if (/logo|icon|avatar|perfil|profile|mapa|map|banner|publicidad/.test(alt + " " + src.toLowerCase())) continue;
      // "esqueleto" de carregamento (retângulos cinza), sprites e imagens padrão não são fotos do imóvel
      if (/placeholder|skeleton|loading|lazy|blank|sprite|spinner|no-?photo|sin-?foto|default/i.test(src)) continue;
      // idealista: só as fotos do anúncio (servidor de imagens deles)
      if (/idealista\./.test(location.hostname) && !/image\.master/.test(src)) continue;
      const w = img.naturalWidth || +img.getAttribute("width") || 0;
      const h = img.naturalHeight || +img.getAttribute("height") || 0;
      if (img.tagName === "IMG" && ((w && w < 200) || (h && h < 150))) continue;   // ícones e faixas/banners
      try { src = new URL(src, location.href).href; } catch { continue; }
      // a mesma foto vem em vários tamanhos/formatos (webp, jpg): conta uma vez só
      const key = photoKey(src);
      if (seenKeys.has(key)) continue;
      seenKeys.add(key);
      urls.push(src);
      if (urls.length >= 12) break;
    }
    return urls;
  }
  // idade que o próprio card mostra: idealista "36 minutos" (último detalhe), Milanuncios/Wallapop "Hace 6 horas"
  const AGE_RE = /^(\d+)\s*(minutos?|min|horas?|h|d[ií]as?|semanas?|mes(?:es)?)$/i;
  function cardAge(n) {
    const det = [...n.querySelectorAll(".item-detail-char .item-detail, .item-detail-char span")].map(e => (e.innerText || "").trim());
    const last = det.reverse().find(t => AGE_RE.test(t));
    if (last) return "hace " + last;
    const m = (n.innerText || "").match(/\bhace\s+(\d+|un|una)\s*(minutos?|min|horas?|h|d[ií]as?|semanas?|mes(?:es)?)\b/i);
    return m ? m[0] : null;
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
      const ad = adLink(n);
      const time = n.querySelector("time");
      out.push({platform: location.hostname.replace(/^www\./, ""), url: ad || (a ? a.href : location.href), _ad: !!ad, seller: sellerOf(n),
        title: (n.querySelector("h1,h2,h3") || {}).innerText || "", text: t,
        published: time ? (time.getAttribute("datetime") || time.innerText) : cardAge(n), group_name: document.title,
        images: photosIn(n)});
    }
    // o mesmo anúncio aparece em vários blocos (card, li, article): fica o bloco com mais texto
    const byAd = new Map(); const rest = [];
    for (const it of out) {
      if (!it._ad) { rest.push(it); continue; }
      const p = byAd.get(it.url);
      if (!p || it.text.length > p.text.length) byAd.set(it.url, it);
    }
    return byAd.size ? [...byAd.values()] : rest;
  }

  // ---------- Detalhe do anúncio: abre a página, clica em "Ver teléfono" e pega o número ----------
  const PHONE_BTN = /(ver|mostrar|muestra|consultar|view|show|see|veure)\s*(o\s*|el\s*|the\s*)?(tel[eé]fono|telefone|tel[eè]fon|phone( number)?|n[uú]mero|tel\.?)|^(llamar|ligar|call|trucar)$|^(tel[eé]fono|telefone|phone)$|ver m[oó]vil/i;
  const PHONE_BTN_SEL = '.see-phones-btn, [class*="see-phone" i], [class*="show-phone" i], [class*="phone-btn" i], [class*="PhoneButton"], [data-testid*="phone" i] button, button[data-testid*="phone" i]';
  const PHONE_RE = /(?:\+|00)?\s?34[\s.-]?[6789](?:[\s.-]?\d){8}|\b[6789]\d{2}(?:[\s.-]?\d{2,3}){2,3}\b/g;
  function phonesIn(doc) {
    const out = [];
    doc.querySelectorAll('a[href^="tel:"]').forEach(a => out.push(decodeURIComponent(a.getAttribute("href").slice(4))));
    doc.querySelectorAll('[class*="phone" i], [class*="telefono" i], [class*="Phone"], [data-testid*="phone" i]')
      .forEach(e => (e.innerText || "").match(PHONE_RE)?.forEach(x => out.push(x)));
    return [...new Set(out.map(x => x.replace(/[^\d+]/g, "")).filter(x => x.replace(/\D/g, "").length >= 9))];
  }
  function detailText(doc) {
    const sel = ['.comment p', '.adCommentsLanguage', '[class*="description" i]', '[class*="Description"]', '[class*="comment" i]', 'article', 'main'];
    for (const q of sel) {
      const t = [...doc.querySelectorAll(q)].map(e => (e.innerText || "").trim()).sort((a, b) => b.length - a.length)[0];
      if (t && t.length > 40) return t.slice(0, 3000);
    }
    return "";
  }
  function detailName(doc) {
    const e = doc.querySelector('.professional-name, .advertiser-name, [class*="advertiser" i] [class*="name" i], [class*="AdvertiserName"], [class*="contact-name" i], [class*="owner-name" i]');
    const t = e ? (e.innerText || "").trim().split("\n")[0] : "";
    return t && t.length < 80 ? t : null;
  }
  function detailSeller(doc) {
    const pro = doc.querySelector('.professional-name, [class*="advertiser" i], [class*="seller" i], [class*="Seller"], [class*="publisher" i], [class*="owner-info" i]');
    const t = pro ? (pro.innerText || "") : "";
    if (/^\s*Particular|\bParticular\b/.test(t)) return "particular";
    if (/^\s*Profesional|\bProfesional\b|Inmobiliaria/i.test(t)) return "profesional";
    if (doc.querySelector('.logo-branding, [class*="agency-logo" i]')) return "profesional";
    return null;
  }
  function loadFrame(url, ms = 15000) {
    return new Promise(resolve => {
      const f = document.createElement("iframe");
      f.style.cssText = "position:fixed;left:-3000px;top:0;width:1200px;height:900px;border:0;opacity:0;pointer-events:none";
      let done = false;
      const fin = ok => { if (done) return; done = true; resolve(ok ? f : (f.remove(), null)); };
      f.onload = () => { try { fin(!!(f.contentDocument && f.contentDocument.body && f.contentDocument.location.href !== "about:blank")); } catch { fin(false); } };
      setTimeout(() => fin(false), ms);
      f.src = url; document.body.appendChild(f);
    });
  }
  // "Não sou robô": o robô NÃO clica. Avisa no título da aba, mostra a verificação e espera a pessoa resolver.
  function hasCaptcha(doc) {
    try {
      if (doc.querySelector('iframe[src*="captcha" i], iframe[src*="recaptcha" i], iframe[src*="hcaptcha" i], iframe[src*="challenges.cloudflare" i], iframe[src*="geetest" i], .geetest_holder, #cf-challenge-running')) return true;
      const t = (doc.body && doc.body.innerText || "").slice(0, 4000);
      return /no eres un robot|no soy un robot|not a robot|n[aã]o sou (um )?rob[oô]|verifica(r|ci[oó]n)? que eres humano|confirm you are human|unusual traffic|tr[aá]fico inusual|acceso bloqueado|completa el captcha|algo se detuvo/i.test(t);
    } catch { return false; }
  }
  async function waitHuman(doc, frame) {
    if (!hasCaptcha(doc)) return true;
    const oldTitle = document.title;
    document.title = "⚠️ SERVIIA: CLIQUE EM 'NÃO SOU ROBÔ'";
    if (frame) frame.style.cssText = "position:fixed;left:0;top:0;width:100vw;height:100vh;border:0;z-index:2147483647;background:#fff";
    const t0 = Date.now();
    while (Date.now() - t0 < 15 * 60000 && !window.__serviiaStop) {   // espera até 15 min
      await sleep(3000);
      if (!hasCaptcha(doc)) break;
    }
    document.title = oldTitle;
    if (frame) frame.style.cssText = "position:fixed;left:-3000px;top:0;width:1200px;height:900px;border:0;opacity:0;pointer-events:none";
    await sleep(2500);
    return !hasCaptcha(doc);
  }

  // anúncio que saiu do ar (alugado/retirado)
  function isGone(doc) {
    const t = (doc.body ? doc.body.innerText : "").slice(0, 4000);
    if (/(este anuncio ya no est[aá] (publicado|disponible)|anuncio (desactivado|eliminado|no disponible|caducado)|ya no est[aá] disponible|this (listing|ad) is no longer available|p[aá]gina no encontrada|no hemos encontrado (el|este) anuncio|este anuncio ya no existe|anuncio no encontrado|ya no est[aá] activo|este producto ya no est[aá] disponible)/i.test(t)) return true;
    return false;
  }
  // o portal mandou para outra página (o anúncio não existe mais): idealista /inmueble/ID, fotocasa/habitaclia com o mesmo número
  function movedAway(url, doc) {
    try {
      const want = (url.match(/\/(\d{6,})(?:[\/_.?-]|$)/) || [])[1];
      if (!want || !/idealista|fotocasa|habitaclia/.test(url)) return false;
      return !(doc.location.href || "").includes(want);
    } catch { return false; }
  }
  async function detail(url, dopts = {}) {
    const click = dopts.click !== false;     // revisão de fotos: não clica em nada, só lê
    const f = await loadFrame(url);
    if (f) {
      try {
        let doc = f.contentDocument;
        await sleep(rnd(700, 1200));
        if (hasCaptcha(doc)) { window.__serviiaCaptcha = true; return null; }
        // aceita cookies só do necessário, se aparecer
        [...doc.querySelectorAll("button")].find(b => /^(rechazar|solo necesarias|continuar sin aceptar)/i.test((b.innerText || "").trim()))?.click();
        // não clica em link que abre outra aba/app (tel:, mailto:, _blank): o número desses já é lido direto do link
        const safe = b => !(b.tagName === "A" && (/^(tel|mailto|whatsapp|sms):/i.test(b.getAttribute("href") || "") || /_blank|_top|_parent/i.test(b.getAttribute("target") || "")));
        const btns = !click ? [] : [...new Set([...doc.querySelectorAll(PHONE_BTN_SEL),
          ...[...doc.querySelectorAll('button, a, [role="button"], span')].filter(b => PHONE_BTN.test((b.innerText || b.getAttribute("aria-label") || "").trim()))])].filter(safe);
        for (const b of btns.slice(0, 3)) { try { b.click(); } catch {} await sleep(rnd(900, 1400)); if (phonesIn(doc).length) break; }
        let phones = phonesIn(doc);
        for (let i = 0; i < 3 && !phones.length && btns.length; i++) { await sleep(700); phones = phonesIn(doc); }
        const ip = /idealista\./.test(location.hostname) ? idealistaPhotos(doc) : [];
        return {phones, text: detailText(doc), name: detailName(doc), seller: detailSeller(doc), images: ip.length ? ip : photosIn(doc.querySelector("main") || doc.body), gone: isGone(doc) || movedAway(url, doc)};
      } catch (e) { /* cai no modo sem clique */ } finally { f.remove(); }
    }
    try {   // o site não deixa abrir dentro da página: lê o HTML (pega número se já estiver visível)
      const html = await (await fetch(url, {credentials: "include"})).text();
      const doc = new DOMParser().parseFromString(html, "text/html");
      const ip = /idealista\./.test(location.hostname) ? idealistaPhotos(doc) : [];
      return {phones: phonesIn(doc), text: detailText(doc), name: detailName(doc), seller: detailSeller(doc), images: ip.length ? ip : photosIn(doc.body), gone: isGone(doc) || movedAway(url, doc)};
    } catch { return null; }
  }
  const PROV_PAREN = /\(\s*(madrid|barcelona|valencia|malaga|sevilla|alicante|alacant|murcia|zaragoza|granada|baleares|illes balears|islas baleares|balears)\s*\)/g;
  const plain = t => (t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  function inCities(text, cities) {
    if (!cities || !cities.length) return true;
    const t = plain(text).replace(PROV_PAREN, " ");
    return cities.some(c => { const n = plain(c).replace(/^l'/, ""); return new RegExp("(^|[^a-z])" + n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([^a-z]|$)").test(t); });
  }
  // não abre (nem clica no telefone) o que o card já mostra que não serve para o SERVIA Home:
  // imobiliária/agência, gente procurando casa, venda de imóvel ou aluguel por noite
  function skipByCard(text) {
    const t = plain(text).replace(/\b(sin|no|abstenerse|nada de)\s+(\w+\s+){0,2}(agencias?|inmobiliarias?|intermediarios?|comision(es)?|honorarios)\b/g, " ");
    if (/\b(inmobiliaria|agencia inmobiliaria|gestion inmobiliaria|honorarios|comision de agencia|real estate|api colegiado)\b/.test(t)) return true;
    if (/\b(busco|buscamos|necesito) (una |un )?(habitacion|piso|casa|estudio|apartamento|alquiler)\b/.test(t)) return true;
    if (/\b(se vende|vendo (piso|casa|apartamento)|en venta|precio de venta)\b/.test(t) && !/alquil/.test(t)) return true;
    if (/\b(por noche|\/noche|airbnb)\b/.test(t)) return true;
    return false;
  }
  async function enrich(items, opts) {
    // entra em cada anúncio novo, clica em "Ver teléfono"/"Llamar" e pega o número (e o texto completo)
    const max = opts.max_details ?? 40;
    const [dmin, dmax] = opts.detail_delay || [1.2, 2.5];   // pausa entre um anúncio e outro (a pausa entre sites continua maior)
    let n = 0;
    for (const it of items) {
      if (!it._ad || it._known || n >= max || window.__serviiaStop || window.__serviiaCaptcha) continue;
      if (it.seller === "profesional") continue;              // imobiliária: nem abre
      if (skipByCard(it.text)) continue;                      // o próprio card já mostra que não serve
      if (!inCities(it.text, opts.cities)) continue;          // página de província: só as cidades do SERVIA Home
      n++;
      const d = await detail(it.url);
      if (d) {
        if (d.text && !it.text.includes(d.text.slice(0, 60))) it.text = (it.text + "\n\n" + d.text).slice(0, 5000);
        if (d.phones.length) { it.phone = d.phones[0]; it.text += "\nTeléfono: " + d.phones.join(" / "); }
        if (d.name && !it.author_name) it.author_name = d.name;
        if (d.seller) it.seller = d.seller;
        if (d.images && d.images.length) it.images = d.images;
      }
      await sleep(rnd(dmin, dmax) * 1000);
    }
    return items;
  }

  async function review(list, opts = {}) {
    const out = [];
    const [dmin, dmax] = opts.detail_delay || [1.2, 2.5];
    for (const r of list) {
      if (window.__serviiaStop) break;
      let d = null;
      try { d = await detail(r.url, {click: false}); } catch { d = null; }
      if (window.__serviiaCaptcha) break;
      out.push({id: r.id, images: d ? (d.images || []) : [], gone: d ? !!d.gone : false, ok: !!d});
      await sleep(rnd(dmin, dmax) * 1000);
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
    window.__serviiaCaptcha = false;
    if (hasCaptcha(document)) return [{_captcha: true, url: location.href, text: "captcha"}];
    // revisão de fotos dos anúncios já salvos (a lista vem do servidor dentro de "city")
    if (typeof opts.city === "string" && opts.city.startsWith("__review__:")) {
      let list = [];
      try { list = JSON.parse(opts.city.slice(11)); } catch {}
      const r = await review(list, opts);
      const res = r.map(x => ({_review: true, id: x.id, images: x.images, gone: x.gone, ok: x.ok, url: "review:" + x.id, text: "review"}));
      if (window.__serviiaCaptcha) res.push({_captcha: true, url: location.href, text: "captcha"});
      return res;
    }
    const all = new Map();
    let dry = 0, oldStreak = 0, knownStreak = 0;
    const known = new Set((opts.known || []).map(normUrl));
    const knownStop = opts.known_stop || 0;
    window.scrollTo(0, 0);
    window.__serviiaStop = false;
    // Idealista em outro idioma: troca para espanhol (vale para as próximas leituras)
    if (location.hostname.includes("idealista.") && document.documentElement.lang && document.documentElement.lang !== "es") {
      const es = [...document.querySelectorAll("a")].find(e => e.dataset && e.dataset.markup === "cambio::idioma::pie::es");
      if (es) { setTimeout(() => es.click(), 300); return []; }
    }
    // página que não existe (endereço errado / anúncio apagado): não fica rolando à toa
    if (!location.hostname.includes("facebook.com") &&
        /no corresponde a ninguna p[aá]gina|n[aã]o corresponde a nenhuma p[aá]gina|p[aá]gina no encontrada|p[aá]gina n[aã]o encontrada|page not found|ya no est[aá] disponible|error 404/i.test((document.body && document.body.innerText || "").slice(0, 3000)) &&
        document.querySelectorAll(SEL.generic).length < 5) return [];
    if (!location.hostname.includes("facebook.com") && hasCaptcha(document)) {
      // a verificação é resolvida numa cópia da página por cima (se a página recarregasse, o robô perderia o fio);
      // liberado o acesso, esta lista é relida na próxima rodada e os anúncios seguintes já abrem normal
      const f = await loadFrame(location.href, 30000);
      if (f) { await waitHuman(f.contentDocument, f); f.remove(); }
      return [];
    }
    // limite de tempo por página: um grupo enorme não pode travar o robô (o resto fica para a próxima rodada)
    // Facebook: leitura profunda (80+ voltas) até 20 min; grupo grande (60+) até 10 min; normal até 5 min
    const fbMin = maxRounds >= 80 ? 20 : maxRounds >= 60 ? 10 : 5;
    const deadline = Date.now() + (opts.max_minutes || (location.hostname.includes("facebook.com") ? fbMin : 20)) * 60000;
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
          if (it._ad && known.size) {
            it._known = known.has(normUrl(it.url));
            knownStreak = it._known ? knownStreak + 1 : 0;
          }
        }
        if (!prev || (!prev.platform_id && it.platform_id) || (!prev.published && it.published)) all.set(k, it);
      }
      if (window.__serviiaStop) break;          // Pausar/Parar: entrega o que já leu
      if (Date.now() > deadline) break;         // passou do tempo: entrega o que já leu
      if (cutoff && oldStreak >= 5) break;      // passou dos dias pedidos (5 posts velhos seguidos)
      if (knownStop && knownStreak >= knownStop) break;   // daqui pra baixo já foi lido nas rodadas anteriores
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
    let res = [...all.values()].filter(it => !cutoff || !it._ts || it._ts >= cutoff - 3600000);
    for (const it of res) { if (opts.city) it.city_hint = opts.city; if (opts.strict) it.city_strict = true; }
    // portais (Idealista, Fotocasa...): entra em cada anúncio para pegar o telefone e o texto completo
    if (!location.hostname.includes("facebook.com") && opts.details !== false) await enrich(res, opts);
    if (known.size) res = res.filter(it => !it._known);     // os já conhecidos nem voltam para o servidor
    if (window.__serviiaCaptcha) res.push({_captcha: true, url: location.href, text: "captcha"});
    return res;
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

  window.__serviia = {collect, extract, fill, whatsapp, review};
})();
