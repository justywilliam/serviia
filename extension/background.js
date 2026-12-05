/* SERVIIA — robô da extensão.
   A cada ciclo: pega a configuração no servidor, abre os grupos cadastrados (em aba de fundo),
   rola, extrai os posts e envia para o painel. Também prepara as ações de automação pendentes. */
const sleep = ms => new Promise(r => setTimeout(r, ms));
const rnd = (a, b) => a + Math.random() * (b - a);

async function cfg() { return chrome.storage.local.get(["server", "key", "cursor", "lastCycle", "lastResult", "running"]); }
async function save(o) { return chrome.storage.local.set(o); }

async function call(path, opt = {}) {
  chrome.storage.local.set({heartbeat: Date.now()});
  const {server, key} = await cfg();
  if (!server || !key) throw new Error("Configure servidor e chave na extensão");
  const r = await fetch(server.replace(/\/$/, "") + "/api" + path, {
    method: opt.method || "GET", headers: {"Content-Type": "application/json", "X-API-Key": key},
    body: opt.body ? JSON.stringify(opt.body) : undefined});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
  return data;
}
async function report(kind, message, detail) { try { await call("/ext/event", {method: "POST", body: {kind, message, detail}}); } catch {} }

function waitLoad(tabId, timeout = 45000) {
  return new Promise(resolve => {
    const t = setTimeout(() => { chrome.tabs.onUpdated.removeListener(fn); resolve(false); }, timeout);
    function fn(id, info) { if (id === tabId && info.status === "complete") { clearTimeout(t); chrome.tabs.onUpdated.removeListener(fn); resolve(true); } }
    chrome.tabs.onUpdated.addListener(fn);
  });
}

// Leitor vindo do servidor (chrome.userScripts). Se não der, usa o leitor que veio na extensão.
let SCRIPT = {version: null, code: null, at: 0};
async function serverScript() {
  if (SCRIPT.code && Date.now() - SCRIPT.at < 5 * 60000) return SCRIPT;
  try { const r = await call("/ext/script"); SCRIPT = {version: r.version, code: r.code, at: Date.now()}; } catch {}
  return SCRIPT;
}
function userScriptsOk() { try { return !!(chrome.userScripts && chrome.userScripts.execute); } catch { return false; } }

async function runInTab(tabId, fn, args = []) {
  const sc = userScriptsOk() ? await serverScript() : {};
  if (sc.code) {
    try {
      // roda o leitor e guarda o resultado na página; depois busca até terminar (serve para leituras longas)
      const call_ = `window.__serviiaDone = false; window.__serviiaResult = null;
        Promise.resolve((${fn.toString()})(...${JSON.stringify(args)}))
          .then(r => { window.__serviiaResult = JSON.stringify(r ?? null); window.__serviiaDone = true; })
          .catch(e => { window.__serviiaResult = JSON.stringify({__error: String(e)}); window.__serviiaDone = true; }); 1;`;
      await chrome.userScripts.execute({target: {tabId}, js: [{code: sc.code + "\n;" + call_}], injectImmediately: true});
      const t0 = Date.now();
      while (Date.now() - t0 < 45 * 60000) {           // até 45 min por grupo
        await sleep(2000);
        chrome.storage.local.set({heartbeat: Date.now()});
        const [r] = await chrome.userScripts.execute({target: {tabId}, js: [{code: "window.__serviiaDone ? window.__serviiaResult : '__wait__'"}]});
        const v = r && r.result;
        if (v !== "__wait__" && v !== undefined) {
          await save({readerSource: `servidor ${sc.version}`});
          const out = JSON.parse(v);
          if (out && out.__error) throw new Error(out.__error);
          return out;
        }
      }
      throw new Error("leitura passou de 45 min");
    } catch (e) { await report("warn", "Leitor do servidor falhou; usando o da extensão", e.message); }
  }
  await save({readerSource: userScriptsOk() ? "extensão (servidor indisponível)" : "extensão (ligue 'Permitir scripts do usuário')"});
  await chrome.scripting.executeScript({target: {tabId}, files: ["extractor.js"]});
  const [res] = await chrome.scripting.executeScript({target: {tabId}, func: fn, args});
  return res && res.result;
}

async function setStopFlag(tabId) {
  const code = "window.__serviiaStop = true;";
  try { if (userScriptsOk()) await chrome.userScripts.execute({target: {tabId}, js: [{code}]}); } catch {}
  try { await chrome.scripting.executeScript({target: {tabId}, func: () => { window.__serviiaStop = true; }}); } catch {}
}

function groupUrl(u) {
  try { const x = new URL(u); if (x.hostname.includes("facebook.com") && /\/groups\//.test(x.pathname)) x.searchParams.set("sorting_setting", "CHRONOLOGICAL"); return x.toString(); }
  catch { return u; }
}

// o Chrome (Economia de memória) "descarta" abas de fundo e troca o número delas: a leitura se perdia no meio
function noDiscard(id) { try { chrome.tabs.update(id, {autoDiscardable: false}).catch(() => {}); } catch {} }

async function trackTab(id, add) {
  const {workTabs = []} = await chrome.storage.local.get("workTabs");
  await save({workTabs: add ? [...workTabs, id] : workTabs.filter(x => x !== id)});
}

// enquanto lê uma página: se o painel pausar/parar (ou "Parar agora"), avisa a página para encerrar
// a leitura e ENTREGAR o que já foi lido (nada se perde)
function watchStop(tabId) {
  const h = setInterval(async () => {
    let stop = (await chrome.storage.local.get("stopRequested")).stopRequested;
    if (!stop) { try { stop = (await call("/ext/status")).state !== "rodando"; } catch {} }
    if (stop) await setStopFlag(tabId);
  }, 5000);
  return () => clearInterval(h);
}

async function collectGroup(g, conf) {
  const tab = await chrome.tabs.create({url: g.open_url || groupUrl(g.url), active: false});
  noDiscard(tab.id);
  await trackTab(tab.id, true);
  try {
    await waitLoad(tab.id);
    await sleep(rnd(3000, 6000));
    const unwatch = watchStop(tab.id);
    const items = await runInTab(tab.id, (o) => window.__serviia.collect(o), [{
      max_rounds: g.max_rounds ?? g.scroll_rounds ?? conf.scroll_rounds, cutoff: g.cutoff_ms || 0,
      delay_seconds: conf.delay_seconds, selectors: conf.selectors}]).finally(unwatch) || [];
    items.forEach(i => { i.group_name = i.group_name || g.name; if (g.region && !i.location_hint) i.location_hint = null; });
    if (!items.length) {
      await report("warn", `Nenhum post lido em ${g.name}`, g.url);
      await call("/ext/ingest", {method: "POST", body: {platform: "facebook", items: [], page: g.name, group_id: g.id, deep: !!g.deep, module: g.module || "servicos"}}).catch(() => {});
      return {fetched: 0};
    }
    return await call("/ext/ingest", {method: "POST", body: {platform: "facebook", items, page: g.name, group_id: g.id, deep: !!g.deep, module: g.module || "servicos"}});
  } finally {
    try { await chrome.tabs.remove(tab.id); } catch {}
    await trackTab(tab.id, false);
  }
}

async function knownUrls(url, t) {
  // anúncios deste site que o servidor já conhece: não abre de novo e para de descer depois de N seguidos
  if (!t.known_stop) return [];
  try { const host = new URL(url).hostname.replace(/^(www|es)\./, ""); return (await call("/ext/known?host=" + encodeURIComponent(host))).urls || []; }
  catch { return []; }
}

async function collectPage(url, conf, t = {}) {
  const known = await knownUrls(url, t);
  const tab = await chrome.tabs.create({url, active: false});
  noDiscard(tab.id);
  await trackTab(tab.id, true);
  let keep = false;
  try {
    await waitLoad(tab.id); await sleep(rnd(3000, 6000));
    const unwatch = watchStop(tab.id);
    const items = await runInTab(tab.id, (o) => window.__serviia.collect(o), [{scroll_rounds: t.scroll_rounds ?? 3, delay_seconds: conf.delay_seconds, selectors: conf.selectors,
      known, known_stop: t.known_stop || 0, max_details: t.max_details, city: t.city || null, strict: !!t.strict, cities: t.cities || null}]).finally(unwatch) || [];
    if (!items.length) return {fetched: 0};
    if (items.some(i => i && i._captcha)) keep = true;   // pediu captcha: a aba fica aberta para a pessoa resolver
    const platform = new URL(url).hostname.replace(/^(www|es)\./, "");
    return await call("/ext/ingest", {method: "POST", body: {platform, items, page: url, module: t.module || "servicos"}});
  } finally {
    if (keep) { try { await chrome.scripting.executeScript({target: {tabId: tab.id}, func: () => { document.title = "⚠️ CAPTCHA — resuelve aquí · " + document.title; }}); } catch {} }
    else { try { await chrome.tabs.remove(tab.id); } catch {} }
    await trackTab(tab.id, false);
  }
}

async function collectWhatsApp(t, conf) {
  // WhatsApp Web: abre cada grupo pelo nome e lê as mensagens recentes (precisa estar logado em web.whatsapp.com)
  const tab = await chrome.tabs.create({url: "https://web.whatsapp.com/", active: false});
  noDiscard(tab.id);
  await trackTab(tab.id, true);
  try {
    await waitLoad(tab.id); await sleep(rnd(12000, 16000));
    const items = await runInTab(tab.id, (g, o) => window.__serviia.whatsapp(g, o), [t.groups, {delay_seconds: conf.delay_seconds}]) || [];
    if (!items.length) return {fetched: 0};
    return await call("/ext/ingest", {method: "POST", body: {platform: "whatsapp", items, page: "WhatsApp", module: t.module || "home"}});
  } finally { try { await chrome.tabs.remove(tab.id); } catch {} await trackTab(tab.id, false); }
}

async function cycle(force = false) {
  const st = await cfg();
  const {heartbeat = 0} = await chrome.storage.local.get("heartbeat");
  // se o Chrome desligou o fundo da extensão no meio da rodada, o "sinal de vida" para de ser atualizado:
  // depois de 3 min sem sinal, a rodada é retomada (a fila está guardada no servidor)
  if (st.running && Date.now() - heartbeat < 3 * 60000) return;
  await save({running: true, runningSince: Date.now(), heartbeat: Date.now()});
  await spanishSites();
  // fecha abas de trabalho que ficaram abertas de uma rodada interrompida
  { const {workTabs = []} = await chrome.storage.local.get("workTabs");
    for (const id of workTabs) { try { await chrome.tabs.remove(id); } catch {} }
    await save({workTabs: []}); }
  const summary = {at: new Date().toISOString(), groups: 0, new: 0, merged: 0, fetched: 0, errors: []};
  try {
    const conf = await call("/ext/config?cycle=1");
    if (conf.collect_active || force) {
      // O servidor decide o que ler, em que ordem e quanto por rodada (lista "tasks").
      // Cada tarefa é enviada ao painel assim que termina.
      await save({stopRequested: false});
      for (const t of conf.tasks || []) {
        // antes de cada grupo/busca: obedece o painel (Pausar/Parar) e o botão "Parar agora"
        const {stopRequested} = await chrome.storage.local.get("stopRequested");
        let state = "rodando";
        try { state = (await call("/ext/status")).state; } catch {}
        if (stopRequested || state !== "rodando") { summary.errors.push(stopRequested ? "parado pelo botão" : `robô ${state} no painel`); break; }
        try {
          const r = t.type === "page" ? await collectPage(t.url, conf, t)
                  : t.type === "whatsapp" ? await collectWhatsApp(t, conf)
                  : await collectGroup(t, conf);
          if (t.type !== "page") summary.groups++;
          summary.fetched += r.fetched || 0; summary.new += r.new || 0; summary.merged += r.merged || 0;
        } catch (e) { summary.errors.push(`${t.name || t.url}: ${e.message}`); await report("error", `Falha em ${t.name || t.url}`, e.message); }
        // marca a tarefa como feita: se pausar agora, o Iniciar continua da próxima
        try { await call("/ext/task_done", {method: "POST", body: {key: t.key}}); } catch {}
        await sleep(rnd(conf.delay_seconds[0], conf.delay_seconds[1]) * 1000);
      }
    }
    await prepareActions();
  } catch (e) {
    summary.errors.push(e.message);
  } finally {
    await save({running: false, lastCycle: summary.at, lastResult: summary});
    const {kickPending} = await chrome.storage.local.get("kickPending");
    if (kickPending) { await save({kickPending: false}); setTimeout(() => cycle(), 1500); }
  }
  return summary;
}

// os portais em espanhol (o Idealista traduz o anúncio para o idioma do navegador)
async function spanishSites() {
  try {
    if (!chrome.cookies) return;
    const exp = Math.floor(Date.now() / 1000) + 365 * 86400;
    for (const name of ["lang", "PARAGLIDE_LOCALE"]) {
      await chrome.cookies.set({url: "https://www.idealista.com/", path: "/", name, value: "es", expirationDate: exp});   // só www
      await chrome.cookies.set({url: "https://www.idealista.com/", domain: ".idealista.com", path: "/", name, value: "es", expirationDate: exp});
    }
  } catch {}
}

async function prepareActions() {
  const acts = await call("/ext/actions");
  for (const a of acts) {
    const tab = await chrome.tabs.create({url: a.group_url, active: false});
    try {
      await waitLoad(tab.id); await sleep(rnd(3000, 5000));
      const r = await runInTab(tab.id, (t) => window.__serviia.fill(t), [a.text]);
      if (r && r.ok) {
        // deixa a aba aberta com o texto pronto; o usuário confere e clica em Publicar
        await call(`/ext/actions/${a.id}`, {method: "POST", body: {status: "aguardando_confirmacao", result: "texto preparado na aba"}});
        const {pending = []} = await chrome.storage.local.get("pending");
        pending.push({id: a.id, tab: tab.id, group: a.group_name}); await save({pending});
      } else {
        await call(`/ext/actions/${a.id}`, {method: "POST", body: {status: "falha", result: (r && r.error) || "erro"}});
        chrome.tabs.remove(tab.id);
      }
    } catch (e) {
      await call(`/ext/actions/${a.id}`, {method: "POST", body: {status: "falha", result: e.message}}).catch(() => {});
    }
  }
}

async function schedule() {
  try {
    const conf = await call("/ext/config");
    chrome.alarms.create("serviia-cycle", {periodInMinutes: 1});
  } catch { chrome.alarms.create("serviia-cycle", {periodInMinutes: 1}); }
}

chrome.runtime.onInstalled.addListener(() => { save({running: false, stopRequested: false}); schedule(); });
chrome.runtime.onStartup.addListener(() => { save({running: false}); schedule(); });
chrome.alarms.onAlarm.addListener(a => { if (a.name === "serviia-cycle") cycle(); });

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    if (msg.type === "test") return reply(await call("/ext/config").then(c => ({ok: true, c})).catch(e => ({ok: false, error: e.message})));
    if (msg.type === "kick") {
      // painel clicou em Iniciar: começa já; se ainda estiver terminando a rodada anterior, começa logo depois
      const {running, heartbeat = 0} = await chrome.storage.local.get(["running", "heartbeat"]);
      if (running && Date.now() - heartbeat < 3 * 60000) { await save({kickPending: true}); return reply({ok: true, queued: true}); }
      cycle(); return reply({ok: true});
    }
    if (msg.type === "cycle") { await save({running: false}); return reply(await cycle(true)); }
    if (msg.type === "stop") {
      // não fecha nada à força: a página em leitura encerra e entrega o que já leu; depois a rodada para
      await save({stopRequested: true});
      const {workTabs = []} = await chrome.storage.local.get("workTabs");
      for (const id of workTabs) await setStopFlag(id);
      return reply({ok: true});
    }
    if (msg.type === "captureTab") {
      const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
      const items = await runInTab(tab.id, () => window.__serviia.extract()) || [];
      const platform = items[0] ? items[0].platform : "web";
      const r = items.length ? await call("/ext/ingest", {method: "POST", body: {platform, items, page: tab.url}}) : {fetched: 0};
      return reply(r);
    }
    if (msg.type === "confirm") {
      await call(`/ext/actions/${msg.id}`, {method: "POST", body: {status: msg.status, result: "confirmado na extensão"}});
      const {pending = []} = await chrome.storage.local.get("pending");
      await save({pending: pending.filter(p => p.id !== msg.id)});
      return reply({ok: true});
    }
  })().catch(e => reply({ok: false, error: e.message}));
  return true;
});
