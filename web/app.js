/* SERVIIA — painel administrativo (sem dependências externas) */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const view = $("#view");
let CATS = [], ME = null, CURRENT = "dashboard", MODE = "servicos";
const IS_HOME = () => MODE === "home";

async function api(path, opt = {}) {
  const r = await fetch("/api" + path, {method: opt.method || "GET", credentials: "same-origin",
    headers: {"Content-Type": "application/json"}, body: opt.body ? JSON.stringify(opt.body) : undefined});
  if (r.status === 401) { showLogin(); throw new Error("não autenticado"); }
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) { toast(data.error || "Erro"); throw new Error(data.error || r.status); }
  return data;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.add("hidden"), 3200); }
function modal(html) { $("#modalBody").innerHTML = html; $("#modal").classList.remove("hidden"); }
function closeModal() { $("#modal").classList.add("hidden"); }
$("#modal").addEventListener("click", e => { if (e.target.id === "modal") closeModal(); });
const fmt = iso => iso ? new Date(iso).toLocaleString("pt-BR", {timeZone: "Europe/Madrid", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}) : "—";
const ago = iso => { if (!iso) return "nunca"; const m = Math.round((Date.now() - new Date(iso)) / 60000); return m < 1 ? "agora" : m < 60 ? `${m} min` : m < 1440 ? `${Math.round(m/60)} h` : `${Math.round(m/1440)} d`; };
const catName = s => (CATS.find(c => c.slug === s) || {}).name || s || "—";

const FRESH = {hoje: ["Hoje", "ok"], ontem: ["Ontem", "info"], "2_dias": ["2 dias", "warn"], antiga: ["Antiga", ""], desconhecida: ["Data desconhecida", "bad"]};
const SRC_STATUS = {identificado: "", em_analise: "info", aguardando_credenciais: "warn", em_desenvolvimento: "info",
  funcionando: "ok", com_falha: "bad", indisponivel: "bad", descontinuado: ""};
const OPP_STATUS = ["nova", "vista", "em_contato", "contratada", "descartada", "arquivada"];
const INTENT = {procura_profissional: "Procura profissional", pedido_orcamento: "Pedido de orçamento", oferece_servico: "Oferece serviço",
  empresa_anuncia: "Empresa anuncia", conversa: "Conversa", publicidade: "Publicidade", contratacao_realizada: "Já contratou", indefinido: "Indefinido"};
const tag = (txt, cls = "") => `<span class="tag ${cls}">${esc(txt)}</span>`;
const fresh = f => tag(...(FRESH[f] || [f, ""]));

/* ------------------------------------------------------------ login / shell */
let SETUP = false;
async function showLogin() {
  $("#shell").classList.add("hidden"); $("#login").classList.remove("hidden");
  try { SETUP = (await (await fetch("/api/setup")).json()).needs_setup; } catch {}
  $("#loginTitle").textContent = SETUP ? "Primeiro acesso: crie o usuário administrador (senha com 8+ caracteres)" : "Painel de oportunidades";
  $("#loginForm button").textContent = SETUP ? "Criar e entrar" : "Entrar";
}
$("#loginForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const r = await fetch(SETUP ? "/api/setup" : "/api/login", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({username: f.get("username"), password: f.get("password")})});
  if (!r.ok) { const d = await r.json().catch(() => ({})); $("#loginErr").textContent = d.error || "Usuário ou senha inválidos"; return; }
  boot();
});
$("#logoutBtn").onclick = async e => { e.preventDefault(); await api("/logout", {method: "POST"}); showLogin(); };
$("#nav").addEventListener("click", e => { const a = e.target.closest("a[data-v]"); if (a) go(a.dataset.v); });

async function setupMode() {
  try { MODE = (await (await fetch("/api/mode")).json()).mode || "servicos"; } catch {}
  if (!IS_HOME()) return;
  // SERVIA Home: menu próprio (anúncios de aluguel + clientes)
  document.title = "SERVIA Home — Administrador";
  $$(".brand").forEach(b => b.textContent = "SERVIA HOME");
  $$('#nav a[data-v="opps"], #nav a[data-v="discovery"], #nav a[data-v="categories"], #nav a[data-v="locations"]').forEach(a => a.remove());
  const auto = $('#nav a[data-v="automation"]'); if (auto) auto.textContent = "Grupos do Facebook";
  const homeLink = $('#nav a[href="/home"]'); if (homeLink) { homeLink.href = "/admin/anuncios"; homeLink.textContent = "🏠 Anúncios encontrados →"; }
  $('#nav a[data-v="dashboard"]').insertAdjacentHTML("afterend", `<a data-v="clientes">Clientes <span id="pendBadge" class="pill"></span></a>
    <a data-v="alugados">Avisos de alugado <span id="rentBadge" class="pill"></span></a>
    <a data-v="convites">🎟️ Convites</a>
    <a data-v="backup">💾 Backup</a>`);
  $('#nav').insertAdjacentHTML("beforeend", `<a href="/" target="_blank" style="font-weight:600">👤 Painel do cliente ↗</a>`);
}
async function boot() {
  try { ME = await api("/me"); } catch { return; }
  SETUP = false;
  $("#login").classList.add("hidden"); $("#shell").classList.remove("hidden");
  $("#meName").textContent = ME.username;
  CATS = await api("/categories");
  go(location.hash.slice(1) || "dashboard");
  refreshBadge(); setInterval(refreshBadge, 15000);
}
async function refreshBadge() {
  try {
    const s = await api("/engine/status");
    const st = {rodando: "🟢 Robô rodando", pausado: "🟡 Robô pausado", parado: "⚪ Robô parado"}[s.state] || s.state;
    $("#engineBadge").innerHTML = `${st}<br><span class="muted">${s.phase === "carga_inicial" ? "Carga inicial (3 dias)" : "Modo contínuo"}</span>`;
    if (IS_HOME()) {
      const cl = (await api("/clients")).items; $("#pendBadge").textContent = cl.filter(c => c.status === "pendiente").length || "";
      const rp = (await api("/home/reports")).items; $("#rentBadge").textContent = rp.filter(r => !["arquivada", "alugada"].includes(r.status)).length || "";
      $("#engineBadge").innerHTML = `${st}<br><span class="muted">${s.next_slot ? "Próxima rodada: " + fmt(s.next_slot) : ""}</span>`;
    } else { const o = await api("/opportunities?unseen=1&size=1"); $("#unseenBadge").textContent = o.total || ""; }
  } catch {}
}
function go(v) {
  CURRENT = v; location.hash = v;
  $$("#nav a").forEach(a => a.classList.toggle("on", a.dataset.v === v));
  (VIEWS[v] || VIEWS.dashboard)();
}

/* ------------------------------------------------------------ helpers de UI */
function bars(rows, label = r => r.k) {
  const max = Math.max(1, ...rows.map(r => r.n));
  return rows.length ? rows.map(r => `<div class="bar"><span class="k" title="${esc(label(r))}">${esc(label(r))}</span>
    <div class="track"><div class="fill" style="width:${(r.n / max * 100).toFixed(1)}%"></div></div><span class="n">${r.n}</span></div>`).join("")
    : `<p class="muted">Sem dados ainda.</p>`;
}
function table(cols, rows, empty = "Nada por aqui ainda.") {
  if (!rows.length) return `<div class="card muted">${empty}</div>`;
  return `<div class="tablewrap"><table><thead><tr>${cols.map(c => `<th>${c[0]}</th>`).join("")}</tr></thead><tbody>${
    rows.map(r => `<tr>${cols.map(c => `<td>${c[1](r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
/* formulário genérico: fields = [{k, label, type: text|number|textarea|json|lines|select|bool, options, full}] */
function formHtml(fields, obj = {}) {
  return `<form class="form" id="gform">${fields.map(f => {
    let v = obj[f.k]; let input;
    if (f.type === "textarea") input = `<textarea name="${f.k}">${esc(v)}</textarea>`;
    else if (f.type === "json") input = `<textarea name="${f.k}">${esc(JSON.stringify(v ?? f.def ?? {}, null, 2))}</textarea>`;
    else if (f.type === "lines") input = `<textarea name="${f.k}">${esc((v || []).join("\n"))}</textarea>`;
    else if (f.type === "select") input = `<select name="${f.k}">${f.options.map(o => { const [val, lab] = Array.isArray(o) ? o : [o, o];
      return `<option value="${esc(val)}" ${String(v ?? f.def ?? "") === String(val) ? "selected" : ""}>${esc(lab)}</option>`; }).join("")}</select>`;
    else if (f.type === "bool") input = `<select name="${f.k}"><option value="1" ${v ? "selected" : ""}>Sim</option><option value="0" ${!v ? "selected" : ""}>Não</option></select>`;
    else input = `<input name="${f.k}" type="${f.type === "number" ? "number" : "text"}" value="${esc(v ?? f.def ?? "")}">`;
    return `<label class="${f.full || ["textarea", "json", "lines"].includes(f.type) ? "full" : ""}">${esc(f.label)}${input}</label>`;
  }).join("")}</form>`;
}
function readForm(fields) {
  const fd = new FormData($("#gform")); const out = {};
  for (const f of fields) {
    let v = fd.get(f.k);
    if (f.type === "number") v = v === "" ? null : Number(v);
    else if (f.type === "bool") v = v === "1" ? 1 : 0;
    else if (f.type === "lines") v = v.split("\n").map(s => s.trim()).filter(Boolean);
    else if (f.type === "json") { try { v = JSON.parse(v || "null"); } catch { throw new Error(`JSON inválido em "${f.label}"`); } }
    out[f.k] = v;
  }
  return out;
}
function editModal(title, fields, obj, onSave, extra = "") {
  modal(`<h2>${esc(title)}</h2>${formHtml(fields, obj)}${extra}<div class="row" style="margin-top:14px;justify-content:flex-end">
    <button class="btn" id="mCancel">Cancelar</button><button class="btn primary" id="mSave">Salvar</button></div>`);
  $("#mCancel").onclick = closeModal;
  $("#mSave").onclick = async () => { try { await onSave(readForm(fields)); closeModal(); toast("Salvo"); } catch (e) { toast(e.message); } };
}
async function crudView({table: t, title, subtitle, fields, cols, newObj = {}}) {
  const rows = await api("/" + t);
  view.innerHTML = `<div class="head"><div><h1>${title}</h1><p class="muted">${subtitle}</p></div>
    <button class="btn primary" id="addBtn">+ Adicionar</button></div>${table([...cols, ["", r => `<button class="btn sm" data-edit="${r.id}">Editar</button> <button class="btn sm danger" data-del="${r.id}">Excluir</button>`]], rows)}`;
  const reload = () => crudView({table: t, title, subtitle, fields, cols, newObj});
  $("#addBtn").onclick = () => editModal("Adicionar", fields, newObj, async d => { await api("/" + t, {method: "POST", body: d}); reload(); });
  view.onclick = async e => {
    const ed = e.target.dataset.edit, del = e.target.dataset.del;
    if (ed) { const r = rows.find(x => x.id == ed); editModal("Editar", fields, r, async d => { await api(`/${t}/${ed}`, {method: "PATCH", body: d}); reload(); }); }
    if (del && confirm("Excluir este registro?")) { await api(`/${t}/${del}`, {method: "DELETE"}); reload(); }
  };
}

/* ------------------------------------------------------------ views */
const VIEWS = {};

VIEWS.dashboard = async () => {
  const s = await api("/stats");
  const e = s.engine;
  const headHome = `<div class="head"><div><h1>SERVIA Home — visão geral</h1><p class="muted">Robô: <b>${esc(e.state)}</b>${e.state === "rodando" ? ` · ${e.pending} páginas/grupos na fila desta rodada` : ""}
    · horários: <b>9h, 15h e 20h (Espanha)</b> · próxima rodada: <b>${e.next_slot ? fmt(e.next_slot) : "—"}</b></p></div>
  <div class="row"><button class="btn primary" data-eng="start">▶ Fazer uma rodada agora</button><button class="btn" data-eng="pause">⏸ Pausar</button><button class="btn danger" data-eng="stop">■ Parar</button></div></div>`;
  const caps = Object.keys(e.captcha_sites || {});
  const capBanner = caps.length ? `<div class="panel" style="border:2px solid #e0a100;background:#fff8e1">
    <b>⚠️ Captcha pedido em: ${caps.map(esc).join(", ")}</b><br>
    A aba do site fica aberta no Chrome: vá nela e clique em "continuar"/"no soy un robot". Se ela já foi fechada, abra aqui:
    ${caps.map(c => `<a class="btn" href="https://www.${esc(c)}/" target="_blank" rel="noopener">Abrir ${esc(c)}</a>`).join(" ")}
    <button class="btn" id="capClear">✕ Tirar aviso</button>
    <p class="muted" style="margin:6px 0 0">O robô segue com os outros sites e tenta esse de novo mais tarde. O aviso some sozinho quando o site volta a funcionar (ou depois de 3 horas).</p></div>` : "";
  view.innerHTML = capBanner + (IS_HOME() ? headHome : `
  <div class="head"><div><h1>Visão geral</h1><p class="muted">Robô: <b>${esc(e.state)}</b> · fase: <b>${e.phase === "carga_inicial" ? "carga inicial (hoje, ontem, anteontem)" : "contínuo — só publicações novas"}</b> · último ciclo: ${ago(e.last_cycle)}</p></div>
  <div class="row"><button class="btn primary" data-eng="start">▶ Iniciar</button><button class="btn" data-eng="pause">⏸ Pausar</button>
  <button class="btn" data-eng="restart">↻ Reiniciar</button><button class="btn" data-eng="reset">Refazer carga inicial</button><button class="btn danger" data-eng="stop">■ Parar</button></div></div>`) + `
  <div class="kpis">
    <div class="kpi"><div class="v">${s.total}</div><div class="l">${IS_HOME() ? "Anúncios no total" : "Oportunidades no total"}</div></div>
    <div class="kpi"><div class="v">${s.today}</div><div class="l">Encontradas hoje</div></div>
    <div class="kpi"><div class="v">${s.unseen}</div><div class="l">Novas não visualizadas</div></div>
    <div class="kpi"><div class="v">${s.by_freshness.hoje}</div><div class="l">Publicadas hoje</div></div>
    <div class="kpi"><div class="v">${s.dup_discarded}</div><div class="l">Duplicadas descartadas</div></div>
    <div class="kpi"><div class="v">${s.old_discarded}</div><div class="l">Antigas descartadas</div></div>
    <div class="kpi"><div class="v">${s.sources_ok}<span class="muted" style="font-size:14px"> / ${s.sources_active}</span></div><div class="l">Fontes funcionando</div></div>
    <div class="kpi"><div class="v" style="color:${s.sources_failed ? "var(--bad)" : "inherit"}">${s.sources_failed}</div><div class="l">Fontes com falha</div></div>
    <div class="kpi"><div class="v">${s.pending_actions}</div><div class="l">Ações de automação pendentes</div></div>
  </div>
  <div class="cols">
    <div class="card"><h2>Por categoria</h2>${bars(s.by_category, r => catName(r.k))}</div>
    <div class="card"><h2>Por cidade / bairro</h2>${bars(s.by_location)}</div>
    <div class="card"><h2>Por plataforma</h2>${bars(s.by_platform)}</div>
    <div class="card"><h2>Atualidade (data original)</h2>${bars(Object.entries(s.by_freshness).map(([k, n]) => ({k: FRESH[k][0], n})))}</div>
    <div class="card"><h2>Descartes por motivo</h2>${bars(s.discards_by_reason)}</div>
  </div>
  <div class="card"><h2>Pesquisas recentes</h2>${table([["Fonte", r => esc(r.source_name)], ["Início", r => fmt(r.started_at)],
    ["Status", r => tag(r.status, r.status === "ok" ? "ok" : r.status === "erro" ? "bad" : "warn")], ["Fase", r => esc(r.phase)],
    ["Lidos", r => r.fetched], ["Novas", r => r.new_count], ["Fundidas", r => r.merged], ["Descartadas", r => r.discarded],
    ["Erro", r => `<span class="muted">${esc((r.error || "").slice(0, 120))}</span>`]], s.recent_runs)}</div>`;
  if ($("#capClear")) $("#capClear").onclick = async () => { await api("/home/captcha_clear", {method: "POST", body: {}}); toast("Aviso removido"); VIEWS.dashboard(); };
  $$("[data-eng]").forEach(b => b.onclick = async () => {
    const a = b.dataset.eng;
    if (a === "reset" && !confirm("Refazer a carga inicial dos últimos 3 dias?")) return;
    await api(`/engine/${a === "reset" ? "restart" : a}`, {method: "POST", body: {reset_initial: a === "reset"}});
    if (["start", "restart", "reset"].includes(a)) window.postMessage({serviia: "kick"}, location.origin);  // a extensão começa na hora
    toast("OK"); refreshBadge(); VIEWS.dashboard();
  });
};

let OPPF = {page: 1, order: "recentes"};
VIEWS.opps = async () => {
  const [sources, locs] = await Promise.all([api("/stats"), api("/locations")]);
  const parents = CATS.filter(c => !c.parent_slug);
  view.innerHTML = `
  <div class="head"><div><h1>Oportunidades</h1><p class="muted">Pessoas procurando contratar serviços. Clique para ver o texto completo, links e histórico.</p></div>
    <div class="row"><button class="btn" id="reclass">Reclassificar</button><button class="btn" id="seenAll">Marcar todas como vistas</button><a class="btn" id="csv">Exportar CSV</a></div></div>
  <div class="filters">
    <input id="fq" placeholder="Buscar no texto, título ou autor…" value="${esc(OPPF.q || "")}">
    <select id="fcategory"><option value="">Categoria</option>${parents.map(c => `<option value="${c.slug}">${esc(c.name)}</option>`).join("")}</select>
    <select id="flocation"><option value="">Localidade</option>${locs.map(l => `<option>${esc(l.name)}</option>`).join("")}</select>
    <select id="fplatform"><option value="">Plataforma</option>${sources.by_platform.map(p => `<option>${esc(p.k)}</option>`).join("")}</select>
    <select id="ffreshness"><option value="">Atualidade</option><option value="recentes">Últimos 3 dias</option><option value="hoje">Hoje</option><option value="ontem">Ontem</option><option value="2_dias">2 dias</option><option value="desconhecida">Data desconhecida</option></select>
    <select id="fstatus"><option value="">Status</option>${OPP_STATUS.map(s => `<option>${s}</option>`).join("")}</select>
    <select id="forder"><option value="recentes">Mais recentes</option><option value="score">Maior qualidade</option><option value="descoberta">Descoberta</option></select>
  </div>
  <div class="row" style="margin-bottom:10px"><label class="row" style="color:var(--ink)"><input type="checkbox" id="funseen" style="width:auto" ${OPPF.unseen ? "checked" : ""}> Só não vistas</label>
    <label class="row" style="color:var(--ink)">Qualidade mínima <input id="fmin_score" type="number" style="width:80px" value="${esc(OPPF.min_score || "")}"></label></div>
  <div id="oppList"></div>`;
  for (const k of ["category", "location", "platform", "freshness", "status", "order"]) $("#f" + k).value = OPPF[k] || (k === "order" ? "recentes" : "");
  const upd = () => { OPPF = {page: 1, q: $("#fq").value, category: $("#fcategory").value, location: $("#flocation").value,
    platform: $("#fplatform").value, freshness: $("#ffreshness").value, status: $("#fstatus").value, order: $("#forder").value,
    unseen: $("#funseen").checked ? "1" : "", min_score: $("#fmin_score").value}; loadOpps(); };
  $$(".filters select, #funseen, #fmin_score").forEach(el => el.onchange = upd);
  let deb; $("#fq").oninput = () => { clearTimeout(deb); deb = setTimeout(upd, 350); };
  $("#reclass").onclick = async () => { const r = await api("/opportunities/reclassify", {method: "POST"}); toast(`${r.moved} movidas para Descartes`); loadOpps(); refreshBadge(); };
  $("#seenAll").onclick = async () => { await api("/opportunities/seen", {method: "POST"}); loadOpps(); refreshBadge(); };
  $("#csv").onclick = () => location.href = "/api/opportunities.csv?" + new URLSearchParams(clean(OPPF));
  loadOpps();
};
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== "" && v != null));
async function loadOpps() {
  const d = await api("/opportunities?" + new URLSearchParams(clean(OPPF)));
  const pages = Math.max(1, Math.ceil(d.total / d.size));
  $("#oppList").innerHTML = `<p class="muted">${d.total} oportunidades</p>` + (d.items.map(o => `
    <div class="opp ${o.seen ? "" : "unseen"}" data-id="${o.id}">
      <div><div class="t">${esc(o.service_label || catName(o.category_slug))} ${o.location_name ? "· " + esc(o.location_name) : ""}</div>
        <div class="x">${esc(o.title ? o.title + "\n" : "")}${esc(o.text)}</div>
        <div class="meta">${fresh(o.freshness)} ${tag(o.platform || "?", "brand")} ${tag(INTENT[o.intent] || o.intent)}
          ${o.urgency === "alta" ? tag("Urgente", "bad") : ""} ${o.duplicates_count ? tag(`+${o.duplicates_count} fontes`, "info") : ""}
          ${tag(o.status, o.status === "nova" ? "ok" : "")} <span class="muted" style="font-size:12px">publicada ${fmt(o.published_at)} · encontrada ${fmt(o.discovered_at)}${o.author_name ? " · " + esc(o.author_name) : ""}</span></div></div>
      <div><div class="score">${o.score ?? "—"}<small>qualidade</small></div>
        <div class="row" style="margin-top:8px;flex-direction:column;gap:4px"><button class="btn sm" data-fb="ruim" data-oid="${o.id}" title="Não é oportunidade — o robô aprende">👎</button>
        <button class="btn sm" data-fb="bom" data-oid="${o.id}" title="Boa oportunidade">👍</button></div></div></div>`).join("") || `<div class="card muted">Nenhuma oportunidade com esses filtros.</div>`) +
    `<div class="pager"><button class="btn sm" id="pPrev" ${d.page <= 1 ? "disabled" : ""}>‹</button> ${d.page} / ${pages} <button class="btn sm" id="pNext" ${d.page >= pages ? "disabled" : ""}>›</button></div>`;
  $("#pPrev").onclick = () => { OPPF.page--; loadOpps(); };
  $("#pNext").onclick = () => { OPPF.page++; loadOpps(); };
  $$(".opp").forEach(el => el.onclick = async e => {
    const b = e.target.closest("[data-fb]");
    if (b) { e.stopPropagation(); await api(`/opportunities/${b.dataset.oid}/feedback`, {method: "POST", body: {label: b.dataset.fb}});
      toast(b.dataset.fb === "ruim" ? "Removida. O robô vai barrar parecidas." : "Marcada como boa"); loadOpps(); refreshBadge(); return; }
    oppDetail(el.dataset.id);
  });
}
async function oppDetail(id) {
  const o = await api("/opportunities/" + id);
  const sd = o.score_detail || {};
  modal(`<div class="head"><div><h2>${esc(o.service_label || catName(o.category_slug))}</h2>${fresh(o.freshness)} ${tag(INTENT[o.intent] || o.intent)} ${tag(o.platform || "?", "brand")}</div>
    <div class="score">${o.score}<small>qualidade</small></div></div>
    ${o.title ? `<b>${esc(o.title)}</b>` : ""}<div class="fulltext">${esc(o.text)}</div>
    <div class="kv">
      <div>Categoria</div><div>${esc(catName(o.category_slug))}${o.subcategory_slug ? " › " + esc(catName(o.subcategory_slug)) : ""}</div>
      <div>Localidade</div><div>${esc(o.location_name || "não identificada")}</div>
      <div>Autor</div><div>${esc(o.author_name || "—")} ${o.author_url ? `· <a href="${esc(o.author_url)}" target="_blank" rel="noopener">perfil</a>` : ""}</div>
      <div>Telefone público</div><div>${esc(o.phone || "—")}</div>
      <div>Publicação</div><div><a href="${esc(o.url)}" target="_blank" rel="noopener">abrir publicação ↗</a></div>
      <div>Data original</div><div>${fmt(o.published_at)} <span class="muted">(${esc(o.date_certainty)}; original: "${esc(o.published_raw)}")</span></div>
      <div>Descoberta</div><div>${fmt(o.discovered_at)}</div>
      <div>Intenção</div><div>${esc(INTENT[o.intent] || o.intent)} (${Math.round((o.intent_conf || 0) * 100)}%) ${o.urgency ? "· urgência " + esc(o.urgency) : ""}</div>
      <div>Classificação</div><div>${esc(o.class_method)} · confiança ${Math.round((o.class_conf || 0) * 100)}% · idioma ${esc(o.language)}</div>
      <div>Pontuação</div><div>${Object.entries(sd).filter(([k]) => typeof sd[k] === "number").map(([k, v]) => `${esc(k)} ${v}`).join(" · ")}
        ${sd.termos ? `<br><span class="muted">termos: ${esc(sd.termos.join(", "))}</span>` : ""}${sd.ia ? `<br><span class="muted">IA: ${esc(sd.ia)}</span>` : ""}</div>
    </div>
    <h2>Fontes (${o.sources.length})</h2>${table([["Plataforma", r => esc(r.platform)], ["Link", r => `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc((r.url || "").slice(0, 70))}</a>`], ["Autor", r => esc(r.author_name || "")], ["Encontrada", r => fmt(r.discovered_at)]], o.sources)}
    <h2 style="margin-top:14px">Histórico</h2>${table([["Quando", r => fmt(r.at)], ["Evento", r => esc(r.event)], ["Detalhe", r => esc(r.detail || "")]], o.history)}
    <div class="row" style="margin-top:14px;justify-content:space-between"><div class="row">Status:
      <select id="oStatus" style="width:auto">${OPP_STATUS.map(s => `<option ${s === o.status ? "selected" : ""}>${s}</option>`).join("")}</select></div>
      <div class="row"><button class="btn" id="oBad">👎 Não é oportunidade</button><button class="btn" id="oGood">👍 Boa</button><button class="btn danger" id="oDel">Excluir registro</button><button class="btn" onclick="closeModal()">Fechar</button></div></div>`);
  $("#oStatus").onchange = async e => { await api("/opportunities/" + id, {method: "PATCH", body: {status: e.target.value}}); toast("Status atualizado"); };
  $("#oBad").onclick = async () => { await api(`/opportunities/${id}/feedback`, {method: "POST", body: {label: "ruim"}}); closeModal(); toast("Removida. O robô vai barrar parecidas."); loadOpps(); };
  $("#oGood").onclick = async () => { await api(`/opportunities/${id}/feedback`, {method: "POST", body: {label: "bom"}}); closeModal(); toast("Marcada como boa"); loadOpps(); };
  $("#oDel").onclick = async () => { if (confirm("Excluir definitivamente (GDPR)?")) { await api("/opportunities/" + id, {method: "DELETE"}); closeModal(); loadOpps(); } };
  refreshBadge();
}

const SOURCE_FIELDS = [
  {k: "name", label: "Nome"}, {k: "connector", label: "Conector", type: "select", options: []},
  {k: "url", label: "Endereço"}, {k: "status", label: "Estado", type: "select", options: Object.keys(SRC_STATUS)},
  {k: "active", label: "Ativa", type: "bool"}, {k: "interval_minutes", label: "Intervalo (min) — vazio = padrão", type: "number"},
  {k: "config", label: "Configuração do conector (JSON)", type: "json"},
  {k: "content_type", label: "Tipo de conteúdo"}, {k: "categories", label: "Categorias relevantes"},
  {k: "access", label: "Possibilidade de acesso"}, {k: "method", label: "Método de integração"},
  {k: "auth_required", label: "Autenticação"}, {k: "api_required", label: "API"},
  {k: "est_cost", label: "Custo estimado"}, {k: "restrictions", label: "Restrições técnicas"},
  {k: "features", label: "Funcionalidades disponíveis", full: true}, {k: "notes", label: "Observações", type: "textarea"},
];
VIEWS.sources = async () => {
  const [rows, conns] = await Promise.all([api("/sources"), api("/connectors")]);
  SOURCE_FIELDS[1].options = conns.map(c => [c.key, c.label]);
  view.innerHTML = `<div class="head"><div><h1>Fontes de pesquisa</h1><p class="muted">Cada fonte tem conector próprio. Uma falha não interrompe as outras. Estado real — "funcionando" só depois de uma coleta bem-sucedida.</p></div>
    <button class="btn primary" id="addSrc">+ Nova fonte</button></div>
  ${table([["Fonte", r => `<b>${esc(r.name)}</b><br><span class="muted">${esc(r.url || "")}</span>`],
    ["Conector", r => `<code>${esc(r.connector)}</code>`], ["Estado", r => tag(r.status, SRC_STATUS[r.status])],
    ["Ativa", r => r.active ? tag("ativa", "ok") : tag("inativa")], ["Última execução", r => ago(r.last_run_at)],
    ["Último sucesso", r => ago(r.last_success_at)], ["Achadas", r => r.items_total],
    ["Erro", r => `<span class="muted" title="${esc(r.last_error || "")}">${esc((r.last_error || "").slice(0, 70))}</span>`],
    ["", r => `<button class="btn sm" data-run="${r.id}">Rodar agora</button> <button class="btn sm" data-tog="${r.id}">${r.active ? "Desativar" : "Ativar"}</button> <button class="btn sm" data-ed="${r.id}">Editar</button> <button class="btn sm danger" data-del="${r.id}">×</button>`]], rows)}`;
  $("#addSrc").onclick = () => editModal("Nova fonte", SOURCE_FIELDS, {connector: "html_generic", status: "identificado", active: 0, config: {}},
    async d => { await api("/sources", {method: "POST", body: d}); VIEWS.sources(); });
  view.onclick = async e => {
    const d = e.target.dataset; const r = rows.find(x => x.id == (d.run || d.tog || d.ed || d.del));
    if (d.run) { e.target.textContent = "rodando…"; const res = await api(`/sources/${d.run}/run`, {method: "POST"});
      toast(res.error ? "Erro: " + res.error.slice(0, 120) : res.push_only ? "Fonte alimentada pela extensão" : `${res.fetched} lidos · ${res.new} novas · ${res.merged} fundidas · ${res.discarded} descartadas`); VIEWS.sources(); }
    if (d.tog) { await api(`/sources/${d.tog}`, {method: "PATCH", body: {active: r.active ? 0 : 1}}); VIEWS.sources(); }
    if (d.ed) editModal("Editar fonte", SOURCE_FIELDS, r, async x => { await api(`/sources/${d.ed}`, {method: "PATCH", body: x}); VIEWS.sources(); });
    if (d.del && confirm("Excluir a fonte?")) { await api(`/sources/${d.del}`, {method: "DELETE"}); VIEWS.sources(); }
  };
};

VIEWS.discovery = async () => {
  const rows = await api("/source_candidates");
  view.innerHTML = `<div class="head"><div><h1>Descoberta de fontes</h1><p class="muted">Procura sites, fóruns e classificados onde pessoas pedem serviços. Analise e promova para fonte.</p></div>
    <button class="btn primary" id="disc">Procurar novas fontes</button></div>
  ${table([["Domínio", r => `<b>${esc(r.domain)}</b><br><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title || r.url)}</a>`],
    ["Trecho", r => `<span class="muted">${esc(r.snippet || "")}</span>`], ["Encontrada por", r => esc(r.found_by)],
    ["Estado", r => tag(r.status, SRC_STATUS[r.status])],
    ["", r => `<button class="btn sm" data-pro="${r.id}">Virar fonte</button> <button class="btn sm" data-ign="${r.id}">Ignorar</button>`]], rows, "Nenhum candidato ainda. Clique em “Procurar novas fontes”.")}`;
  $("#disc").onclick = async e => { e.target.textContent = "Procurando…"; const r = await api("/discovery/run", {method: "POST"}); toast(`${r.added} novos candidatos`); VIEWS.discovery(); };
  view.onclick = async e => {
    if (e.target.dataset.pro) { await api(`/source_candidates/${e.target.dataset.pro}/promote`, {method: "POST"}); toast("Criada em Fontes (inativa, em análise)"); VIEWS.discovery(); }
    if (e.target.dataset.ign) { await api(`/source_candidates/${e.target.dataset.ign}`, {method: "PATCH", body: {status: "descontinuado"}}); VIEWS.discovery(); }
  };
};

VIEWS.categories = async () => {
  await crudView({table: "categories", title: "Categorias de serviços",
    subtitle: "Edite sem mexer no código. Palavras-chave em espanhol, português e inglês (uma por linha). Frases implícitas = pedidos que não usam o nome do serviço.",
    fields: [{k: "name", label: "Nome"}, {k: "slug", label: "Identificador (sem espaços)"},
      {k: "parent_slug", label: "Categoria pai (vazio = principal)", type: "select", options: [["", "— principal —"], ...CATS.filter(c => !c.parent_slug).map(c => [c.slug, c.name])]},
      {k: "priority", label: "Prioridade (1-10)", type: "number"}, {k: "active", label: "Ativa", type: "bool"},
      {k: "keywords", label: "Palavras-chave", type: "lines"}, {k: "phrases", label: "Frases implícitas", type: "lines"},
      {k: "negative", label: "Termos negativos (descartam)", type: "lines"}],
    cols: [["Nome", r => `${r.parent_slug ? "↳ " : "<b>"}${esc(r.name)}${r.parent_slug ? "" : "</b>"}`], ["Slug", r => `<code>${esc(r.slug)}</code>`],
      ["Palavras", r => `<span class="muted">${esc((r.keywords || []).slice(0, 8).join(", "))}${(r.keywords || []).length > 8 ? "…" : ""}</span>`],
      ["Ativa", r => r.active ? tag("sim", "ok") : tag("não")]],
    newObj: {active: 1, priority: 5, keywords: [], phrases: [], negative: []}});
  CATS = await api("/categories");
};

VIEWS.locations = () => crudView({table: "locations", title: "Localidades",
  subtitle: "Cidades, bairros, regiões e países. Aliases = outras grafias (ex.: Alacant, Elx). Pronto para expandir para Espanha, Portugal e Brasil.",
  fields: [{k: "name", label: "Nome"}, {k: "kind", label: "Tipo", type: "select", options: ["bairro", "municipio", "regiao", "provincia", "pais"]},
    {k: "parent", label: "Pertence a"}, {k: "country", label: "País (ES/PT/BR…)"}, {k: "province", label: "Província/estado"},
    {k: "priority", label: "Prioridade", type: "number"}, {k: "active", label: "Ativa", type: "bool"}, {k: "aliases", label: "Aliases (um por linha)", type: "lines"}],
  cols: [["Nome", r => `<b>${esc(r.name)}</b>`], ["Tipo", r => esc(r.kind)], ["Pertence a", r => esc(r.parent || "")],
    ["Aliases", r => `<span class="muted">${esc((r.aliases || []).join(", "))}</span>`], ["Ativa", r => r.active ? tag("sim", "ok") : tag("não")]],
  newObj: {kind: "municipio", country: "ES", active: 1, priority: 5, aliases: []}});

let AUTOTAB = "groups";
VIEWS.automation = async () => {
  const [groups, tpls, tasks, acts, settings] = await Promise.all([api("/fb_groups"), api("/automation_templates"), api("/automation_tasks"), api("/actions"), api("/settings")]);
  const gName = id => (groups.find(g => g.id == id) || {}).name || id;
  view.innerHTML = `<div class="head"><div><h1>Automação do Facebook</h1><p class="muted">Módulo separado do motor de pesquisa. Os grupos cadastrados aqui também são os que a extensão lê para achar oportunidades.</p></div>
    <div class="row">Automação ${settings.automation_enabled ? tag("ligada", "ok") : tag("desligada")}<button class="btn" id="autoTog">${settings.automation_enabled ? "Desligar" : "Ligar"} rotinas</button></div></div>
  <div class="tabs">${[["groups", `Grupos (${groups.length})`], ["tpls", `Modelos (${tpls.length})`], ["tasks", `Rotinas (${tasks.length})`], ["acts", `Fila de ações (${acts.filter(a => ["pendente", "aguardando_confirmacao", "em_execucao"].includes(a.status)).length})`]]
    .map(([k, l]) => `<a data-tab="${k}" class="${AUTOTAB === k ? "on" : ""}">${l}</a>`).join("")}</div><div id="autoBody"></div>`;
  $("#autoTog").onclick = async () => { await api("/settings", {method: "PUT", body: {automation_enabled: !settings.automation_enabled}}); VIEWS.automation(); };
  $$(".tabs a").forEach(a => a.onclick = () => { AUTOTAB = a.dataset.tab; VIEWS.automation(); });
  const body = $("#autoBody");
  const parents = [["", "—"], ...CATS.filter(c => !c.parent_slug).map(c => [c.slug, c.name])];
  const sub = (t, fields, cols, rows, newObj, extraBtns = () => "") => {
    body.innerHTML = `<div class="row" style="justify-content:flex-end;margin-bottom:10px"><button class="btn primary" id="aAdd">+ Adicionar</button></div>` +
      table([...cols, ["", r => `${extraBtns(r)} <button class="btn sm" data-ae="${r.id}">Editar</button> <button class="btn sm danger" data-ad="${r.id}">×</button>`]], rows);
    $("#aAdd").onclick = () => editModal("Adicionar", fields, newObj, async d => { await api("/" + t, {method: "POST", body: d}); VIEWS.automation(); });
    body.onclick = async e => {
      const d = e.target.dataset;
      if (d.ae) editModal("Editar", fields, rows.find(r => r.id == d.ae), async x => { await api(`/${t}/${d.ae}`, {method: "PATCH", body: x}); VIEWS.automation(); });
      if (d.ad && confirm("Excluir?")) { await api(`/${t}/${d.ad}`, {method: "DELETE"}); VIEWS.automation(); }
      if (d.arun) { const r = await api(`/automation_tasks/${d.arun}/run`, {method: "POST"}); toast(`${r.created} ações criadas`); AUTOTAB = "acts"; VIEWS.automation(); }
    };
  };
  if (AUTOTAB === "groups") sub("fb_groups",
    [{k: "name", label: "Nome do grupo"}, {k: "url", label: "Link do grupo"}, {k: "group_id", label: "ID do grupo (opcional)"},
     {k: "membership", label: "Relação", type: "select", options: [["admin", "Administrado por mim"], ["membro", "Sou membro"], ["terceiro", "Grupo de terceiros"]]},
     {k: "category_slug", label: "Categoria", type: "select", options: parents}, {k: "region", label: "Região"},
     {k: "active", label: "Ativo (a extensão lê este grupo)", type: "bool"}, {k: "notes", label: "Notas", type: "textarea"}],
    [["Grupo", r => `<b>${esc(r.name)}</b><br><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.url || "")}</a>`],
     ["Relação", r => tag({admin: "Administro", membro: "Membro", terceiro: "Terceiros"}[r.membership] || r.membership, r.membership === "admin" ? "ok" : r.membership === "membro" ? "info" : "")],
     ["Categoria", r => esc(catName(r.category_slug))], ["Região", r => esc(r.region || "")], ["Ativo", r => r.active ? tag("sim", "ok") : tag("não")]],
    groups, {membership: "membro", active: 1});
  if (AUTOTAB === "tpls") sub("automation_templates",
    [{k: "name", label: "Nome"}, {k: "kind", label: "Tipo", type: "select", options: [["post", "Publicação"], ["comment", "Comentário"]]},
     {k: "category_slug", label: "Categoria", type: "select", options: parents}, {k: "language", label: "Idioma", type: "select", options: ["es", "pt", "en"]},
     {k: "active", label: "Ativo", type: "bool"},
     {k: "text", label: "Texto — use {grupo}, {regiao} e variações {Hola|Buenas|Hola a todos}", type: "textarea"}],
    [["Modelo", r => `<b>${esc(r.name)}</b>`], ["Tipo", r => esc(r.kind)], ["Idioma", r => esc(r.language)],
     ["Texto", r => `<span class="muted">${esc((r.text || "").slice(0, 140))}</span>`]],
    tpls, {kind: "post", language: "es", active: 1, text: ""});
  if (AUTOTAB === "tasks") sub("automation_tasks",
    [{k: "name", label: "Nome da rotina"}, {k: "kind", label: "Tipo", type: "select", options: [["post", "Publicação"], ["comment", "Comentário"]]},
     {k: "template_id", label: "Modelo", type: "select", options: tpls.map(t => [t.id, t.name])},
     {k: "mode", label: "Execução", type: "select", options: [["extension", "Pela extensão (navegador)"], ["api", "Graph API (se houver token)"], ["manual", "Manual (só preparar)"]]},
     {k: "active", label: "Ativa", type: "bool"},
     {k: "group_ids", label: "Grupos (JSON com IDs) — ex.: [1,2,3]. IDs: " + groups.map(g => `${g.id}=${g.name}`).join(", "), type: "json", def: []},
     {k: "schedule", label: 'Horários (JSON) — ex.: {"days":[0,1,2,3,4],"times":["09:30","19:00"]} (0=segunda)', type: "json", def: {days: [0, 1, 2, 3, 4, 5, 6], times: ["10:00"]}}],
    [["Rotina", r => `<b>${esc(r.name)}</b>`], ["Modelo", r => esc((tpls.find(t => t.id == r.template_id) || {}).name || "—")],
     ["Grupos", r => esc((r.group_ids || []).map(gName).join(", "))], ["Horários", r => esc(((r.schedule || {}).times || []).join(", "))],
     ["Execução", r => esc(r.mode)], ["Ativa", r => r.active ? tag("sim", "ok") : tag("não")], ["Última", r => ago(r.last_run_at)]],
    tasks, {kind: "post", mode: "extension", active: 0, group_ids: [], schedule: {days: [0, 1, 2, 3, 4, 5, 6], times: ["10:00"]}},
    r => `<button class="btn sm" data-arun="${r.id}">Executar agora</button>`);
  if (AUTOTAB === "acts") {
    body.innerHTML = table([["Quando", r => fmt(r.created_at)], ["Rotina", r => esc(r.task_name || "")],
      ["Grupo", r => `<a href="${esc(r.group_url)}" target="_blank" rel="noopener">${esc(r.group_name || "")}</a>`],
      ["Texto", r => `<span class="muted">${esc((r.text || "").slice(0, 160))}</span> <a data-copy="${r.id}">copiar</a>`],
      ["Execução", r => esc(r.mode)], ["Status", r => tag(r.status, r.status === "executada" ? "ok" : r.status === "falha" ? "bad" : "warn")],
      ["Resultado", r => `<span class="muted">${esc((r.result || "").slice(0, 80))}</span>`],
      ["", r => ["executada", "cancelada"].includes(r.status) ? "" : `<button class="btn sm" data-done="${r.id}">Marcar executada</button> <button class="btn sm" data-cancel="${r.id}">Cancelar</button>`]], acts);
    body.onclick = async e => {
      const d = e.target.dataset;
      if (d.copy) { await navigator.clipboard.writeText(acts.find(a => a.id == d.copy).text); toast("Texto copiado"); }
      if (d.done) { await api(`/actions/${d.done}`, {method: "PATCH", body: {status: "executada", result: "marcada manualmente"}}); VIEWS.automation(); }
      if (d.cancel) { await api(`/actions/${d.cancel}`, {method: "PATCH", body: {status: "cancelada"}}); VIEWS.automation(); }
    };
  }
};

VIEWS.extension = async () => {
  const [keys, evs] = await Promise.all([api("/api_keys"), api("/extension/events")]);
  view.innerHTML = `<div class="head"><div><h1>Extensão Chrome</h1><p class="muted">A extensão lê os grupos do Facebook (e outros sites) no navegador logado e envia ao servidor. Crie uma chave e cole na extensão.</p></div>
    <button class="btn primary" id="newKey">+ Nova chave</button></div><div id="keyOut"></div>
  <div class="card" style="margin-bottom:14px"><h2>Como instalar</h2><ol class="muted" style="margin:0;padding-left:18px">
    <li>No Chrome, abra <code>chrome://extensions</code> e ligue o <b>Modo do desenvolvedor</b>.</li>
    <li><a href="/static/${IS_HOME() ? "serviia-home-extensao.zip" : "serviia-extensao.zip"}" download>Baixe a extensão${IS_HOME() ? " SERVIA Home (ícone SH vermelho)" : ""} aqui</a> e descompacte numa pasta do computador.</li>
    <li>Clique em <b>Carregar sem compactação</b> e escolha a pasta descompactada.</li>
    <li>Abra a extensão, informe o endereço deste painel (<code>${esc(location.origin)}</code>) e a chave criada aqui.</li>
    <li>Cadastre os grupos em <b>Automação Facebook › Grupos</b> e inicie o robô. A extensão percorre os grupos sozinha a cada ciclo.</li></ol></div>
  <h2>Chaves</h2>${table([["Nome", r => esc(r.name)], ["Prefixo", r => `<code>${esc(r.prefix)}…</code>`], ["Ativa", r => r.active ? tag("sim", "ok") : tag("revogada", "bad")],
    ["Criada", r => fmt(r.created_at)], ["Último uso", r => ago(r.last_used_at)], ["", r => r.active ? `<button class="btn sm danger" data-rev="${r.id}">Revogar</button>` : ""]], keys)}
  <h2 style="margin-top:16px">Atividade da extensão</h2>${table([["Quando", r => fmt(r.at)], ["Chave", r => esc(r.key_name || "")], ["Tipo", r => esc(r.kind)],
    ["Detalhe", r => `<span class="muted">${esc((r.detail || "").slice(0, 200))}</span>`]], evs)}`;
  $("#newKey").onclick = async () => { const r = await api("/api_keys", {method: "POST", body: {name: prompt("Nome da chave", "Chrome principal") || "Extensão"}});
    $("#keyOut").innerHTML = `<div class="card" style="margin-bottom:14px"><b>Copie agora — ela não será mostrada de novo:</b><div class="keybox">${esc(r.key)}</div></div>`; };
  view.onclick = async e => { if (e.target.dataset.rev && confirm("Revogar a chave?")) { await api(`/api_keys/${e.target.dataset.rev}`, {method: "DELETE"}); VIEWS.extension(); } };
};

let HISTTAB = "runs";
VIEWS.history = async () => {
  const lvl = HISTTAB === "errors" ? "?level=error" : "";
  const rows = HISTTAB === "runs" ? await api("/runs") : await api("/logs" + lvl);
  view.innerHTML = `<div class="head"><div><h1>Histórico e erros</h1><p class="muted">Pesquisas realizadas, atividades e falhas de cada módulo.</p></div></div>
    <div class="tabs">${[["runs", "Pesquisas"], ["logs", "Atividades"], ["errors", "Erros e falhas"]].map(([k, l]) => `<a data-tab="${k}" class="${HISTTAB === k ? "on" : ""}">${l}</a>`).join("")}</div>
    ${HISTTAB === "runs" ? table([["Fonte", r => esc(r.source_name)], ["Início", r => fmt(r.started_at)], ["Fim", r => fmt(r.finished_at)],
      ["Status", r => tag(r.status, r.status === "ok" ? "ok" : r.status === "erro" ? "bad" : "warn")], ["Fase", r => esc(r.phase)],
      ["Lidos", r => r.fetched], ["Novas", r => r.new_count], ["Fundidas", r => r.merged], ["Descartadas", r => r.discarded], ["Obs.", r => `<span class="muted">${esc(r.error || "")}</span>`]], rows)
    : table([["Quando", r => fmt(r.at)], ["Nível", r => tag(r.level, r.level === "error" ? "bad" : r.level === "warn" ? "warn" : "")], ["Módulo", r => esc(r.module)],
      ["Mensagem", r => esc(r.message)], ["Detalhe", r => `<span class="muted">${esc((r.detail || "").slice(0, 300))}</span>`]], rows)}`;
  $$(".tabs a").forEach(a => a.onclick = () => { HISTTAB = a.dataset.tab; VIEWS.history(); });
};

let DISCR = "";
VIEWS.discards = async () => {
  const d = await api("/discards" + (DISCR ? "?reason=" + DISCR : ""));
  view.innerHTML = `<div class="head"><div><h1>Descartes</h1><p class="muted">Nada é apagado em silêncio: tudo que foi descartado fica aqui com o motivo, para auditoria. Dá para restaurar.</p></div>
    <select id="dr" style="width:auto"><option value="">Todos os motivos</option>${Object.entries(d.reasons).map(([k, v]) => `<option value="${k}" ${k === DISCR ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
  ${table([["Quando", r => fmt(r.at)], ["Motivo", r => tag(d.reasons[r.reason] || r.reason, r.reason === "duplicada" ? "info" : "")],
    ["Texto", r => `${r.title ? `<b>${esc(r.title)}</b><br>` : ""}<span class="muted">${esc((r.excerpt || "").slice(0, 220))}</span>`],
    ["Plataforma", r => esc(r.platform || "")], ["Detalhe", r => `<span class="muted">${esc(r.detail || "")}${r.duplicate_of ? ` → #${r.duplicate_of}` : ""}</span>`],
    ["", r => `<a href="${esc(r.url)}" target="_blank" rel="noopener">abrir</a> ${r.reason !== "duplicada" ? `<button class="btn sm" data-rest="${r.id}">Restaurar</button>` : ""}`]], d.items)}`;
  $("#dr").onchange = e => { DISCR = e.target.value; VIEWS.discards(); };
  view.onclick = async e => { if (e.target.dataset.rest) { await api(`/discards/${e.target.dataset.rest}/restore`, {method: "POST"}); toast("Restaurada como oportunidade"); VIEWS.discards(); } };
};

const SETTING_LABELS = {
  default_interval_minutes: "Intervalo padrão entre pesquisas (min)", initial_days: "Dias da carga inicial",
  overlap_minutes: "Margem de sobreposição entre consultas (min)", max_workers: "Fontes em paralelo",
  source_timeout_seconds: "Tempo máximo por fonte (s)", failures_to_mark_failed: "Falhas seguidas para marcar 'com falha'",
  accept_unknown_dates: "Guardar publicações sem data (separadas)", historical_search_days: "Pesquisa histórica (dias, 0 = desligada)",
  min_intent_confidence: "Confiança mínima de intenção (0-1)", accepted_intents: "Intenções aceitas",
  dedup_similarity: "Similaridade para duplicata (0-1)", dedup_similarity_same_author: "Similaridade p/ mesmo autor/telefone",
  dedup_window_days: "Janela de deduplicação (dias)", dedup_use_ai: "Usar IA na deduplicação", store_phones: "Guardar telefones públicos",
  retention_days: "Retenção de dados (dias)", search_queries_per_run: "Consultas por execução (buscador)",
  search_engine_freshness: "Atualidade no buscador (d/w)", languages: "Idiomas", score_weights: "Pesos da pontuação",
  ai_classification: "Classificação (auto / regras / ia)", category_intents: "Intenções aceitas por categoria", extension_scroll_rounds: "Extensão: rolagens por grupo (visitas seguintes)", extension_initial_scroll_rounds: "Extensão: rolagens na 1ª visita (cobre 3 dias)", extension_deep_visits: "Extensão: leituras completas de 3 dias por grupo", extension_max_rounds_deep: "Extensão: limite de rolagens (3 dias)", extension_max_rounds_today: "Extensão: limite de rolagens (dia)",
  extension_delay_seconds: "Extensão: pausa entre ações [mín, máx] (s)", extension_groups_per_cycle: "Extensão: grupos por ciclo", extension_pages_per_cycle: "Extensão: buscas de classificados por ciclo",
  extension_cycle_minutes: "Extensão: intervalo entre ciclos (min)", ui_page_size: "Itens por página", automation_enabled: "Rotinas de automação ligadas",
};
const HOME_LABELS = {
  home_schedule: "Horários das rodadas (Espanha), ex.: [\"09:00\",\"15:00\",\"20:00\"]", schedule_enabled: "Rodadas automáticas nos horários ligadas",
  home_days: "1ª rodada: buscar anúncios dos últimos (dias)", home_known_stop: "Parar a lista depois de N anúncios já conhecidos seguidos",
  home_max_details: "Máximo de anúncios abertos por página (clique no telefone)", home_page_scroll_rounds: "Rolagens por página de portal",
  home_plans: "Planos e preços (meses, preço em €, actualizaciones = texto 1 ou 3 vezes por dia, destacado = plano em destaque)", home_promo_label: "Faixa da promoção (deixe vazio para tirar)",
  home_payments: "Formas de pagamento mostradas", home_show_testimonials: "Mostrar depoimentos para o público (só depois da autorização dos clientes)",
  home_testimonials: "Depoimentos (nome, país e texto em es/pt/en, código da bandeira br/es/dz/ma)", home_rented_threshold: "Avisos de \"já alugado\" para o anúncio sair sozinho", home_require_phone: "Só aceitar anúncio com telefone", client_default_months: "Aprovação de cliente: meses de acesso (padrão)", home_only_private: "Só particulares (sem imobiliárias)",
  extension_delay_seconds: "Pausa entre ações [mín, máx] (s)", dedup_similarity: "Similaridade para duplicata (0-1)",
  dedup_window_days: "Janela de deduplicação (dias)", retention_days: "Retenção de dados (dias)", extension_max_rounds_deep: "Facebook: limite de rolagens (1ª leitura)",
  extension_max_rounds_today: "Facebook: limite de rolagens (leituras seguintes)",
};
VIEWS.settings = async () => {
  const s = await api("/settings");
  if (IS_HOME() && !("schedule_enabled" in s)) s.schedule_enabled = true;
  const LBL = IS_HOME() ? HOME_LABELS : SETTING_LABELS;
  const keys = Object.keys(LBL).filter(k => k in s);
  const users = ME.role === "admin" ? await api("/users") : [];
  view.innerHTML = `<div class="head"><div><h1>Configurações</h1><p class="muted">Todos os parâmetros operacionais. Durante os testes nada é limite definitivo.</p></div>
    <button class="btn primary" id="saveSet">Salvar</button></div>
  <div class="card" style="margin-bottom:14px"><h2>Atualização do sistema</h2><p class="muted">Baixa a versão mais nova do GitHub e reinicia o SERVIIA (leva ~30 segundos).</p>
    <button class="btn primary" id="sysUpd">Atualizar sistema</button> <span id="updOut" class="muted"></span></div>
  <div class="card" style="margin-bottom:14px"><h2>Limpar dados de pesquisa</h2><p class="muted">Apaga oportunidades, descartes e histórico (Serviços e Home) e zera a memória de leitura dos grupos. Mantém configurações, grupos, fontes, cidades, usuários, chaves e o aprendizado (👎/👍).</p>
    <button class="btn danger" id="sysReset">Limpar dados de pesquisa</button></div>
  <div class="card"><form class="form" id="setForm">${keys.map(k => {
    const v = s[k]; const lab = esc(LBL[k]);
    if (typeof v === "boolean") return `<label>${lab}<select name="${k}" data-t="bool"><option value="1" ${v ? "selected" : ""}>Sim</option><option value="0" ${!v ? "selected" : ""}>Não</option></select></label>`;
    if (typeof v === "number") return `<label>${lab}<input name="${k}" data-t="num" type="number" step="any" value="${v}"></label>`;
    if (typeof v === "object") return `<label class="full">${lab}<textarea name="${k}" data-t="json">${esc(JSON.stringify(v))}</textarea></label>`;
    return `<label>${lab}<input name="${k}" value="${esc(v)}"></label>`;
  }).join("")}</form></div>
  ${ME.role === "admin" ? `<h2 style="margin-top:18px">Usuários do painel</h2>${table([["Usuário", r => esc(r.username)], ["Papel", r => esc(r.role)], ["Último login", r => fmt(r.last_login)],
    ["", r => `<button class="btn sm" data-pw="${r.id}">Trocar senha</button> ${r.id !== ME.id ? `<button class="btn sm danger" data-ud="${r.id}">Remover</button>` : ""}`]], users)}
    <button class="btn" id="addUser" style="margin-top:10px">+ Usuário</button>` : ""}`;
  $("#sysUpd").onclick = async () => {
    $("#updOut").textContent = "Atualizando…";
    try { const r = await api("/system/update", {method: "POST"});
      $("#updOut").textContent = r.restarting ? "Atualizado! Reiniciando… a página recarrega em 30 s." : (r.ok ? "Já está na versão mais nova." : "Erro: " + r.log);
      if (r.restarting) setTimeout(() => location.reload(), 30000);
    } catch (e) { $("#updOut").textContent = "Erro: " + e.message; }
  };
  $("#sysReset").onclick = async () => {
    if (!confirm("Apagar TODOS os dados de pesquisa (Serviços e Home)? Isso não pode ser desfeito.")) return;
    await api("/system/reset_data", {method: "POST"}); toast("Dados de pesquisa apagados"); refreshBadge();
  };
  $("#saveSet").onclick = async () => {
    const out = {};
    try { $$("#setForm [name]").forEach(el => { const t = el.dataset.t; out[el.name] = t === "bool" ? el.value === "1" : t === "num" ? Number(el.value) : t === "json" ? JSON.parse(el.value) : el.value; }); }
    catch { return toast("JSON inválido em algum campo"); }
    await api("/settings", {method: "PUT", body: out}); toast("Configurações salvas");
  };
  if (ME.role !== "admin") return;
  $("#addUser").onclick = async () => { const u = prompt("Usuário"); const p = u && prompt("Senha (mín. 6)"); if (p) { await api("/users", {method: "POST", body: {username: u, password: p, role: "operador"}}); VIEWS.settings(); } };
  view.onclick = async e => {
    if (e.target.dataset.pw) { const p = prompt("Nova senha (mín. 6)"); if (p && p.length >= 6) { await api(`/users/${e.target.dataset.pw}`, {method: "PATCH", body: {password: p}}); toast("Senha alterada"); } }
    if (e.target.dataset.ud && confirm("Remover usuário?")) { await api(`/users/${e.target.dataset.ud}`, {method: "DELETE"}); VIEWS.settings(); }
  };
};

/* ------------------------------------------------------------ SERVIA Home: clientes */
const CLI_ST = {pendiente: ["Aguardando aprovação", "warn"], aprobado: ["Ativo", "ok"], vencido: ["Vencido", "bad"],
  rechazado: ["Rejeitado", "bad"], bloqueado: ["Bloqueado", "bad"]};
const fmtDay = iso => iso ? new Date(iso).toLocaleDateString("pt-BR", {timeZone: "Europe/Madrid"}) : "—";
function daysLeft(iso) { if (!iso) return ""; const d = Math.ceil((new Date(iso) - Date.now()) / 86400000); return d >= 0 ? `faltam ${d} dia${d === 1 ? "" : "s"}` : `venceu há ${-d} dia${d === -1 ? "" : "s"}`; }
function approveModal(c, renew, def) {
  const opts = Array.from({length: 12}, (_, i) => i + 1).map(n => `<option value="${n}" ${n === def ? "selected" : ""}>${n} ${n === 1 ? "mês" : "meses"}</option>`).join("");
  modal(`<h2>${renew ? "Renovar" : "Aprovar"} — ${esc(c.name)}</h2>
    <p class="muted">${renew && c.status === "aprobado" ? `O acesso vence em <b>${fmtDay(c.expires_at)}</b>. Os meses escolhidos são somados a partir dessa data.` : "O acesso começa hoje e termina no mesmo dia do mês, depois dos meses escolhidos (ex.: 05/12 + 1 mês = 05/01)."}</p>
    <label>Liberar acesso por<select id="apMonths" style="margin-top:6px">${opts}</select></label>
    <p class="muted" id="apUntil" style="margin-top:10px"></p>
    <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">Cancelar</button><button class="btn primary" id="apOk">${renew ? "Renovar" : "Aprovar"}</button></div>`);
  const prev = () => {
    const n = +$("#apMonths").value; const base = renew && c.status === "aprobado" && c.expires_at && new Date(c.expires_at) > new Date() ? new Date(c.expires_at) : new Date();
    const d = new Date(base); const day = d.getDate(); d.setDate(1); d.setMonth(d.getMonth() + n); d.setDate(Math.min(day, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
    $("#apUntil").innerHTML = `Acesso até <b>${d.toLocaleDateString("pt-BR")}</b>`;
  };
  $("#apMonths").onchange = prev; prev();
  $("#apOk").onclick = async () => { await api(`/clients/${c.id}`, {method: "PATCH", body: {status: "aprobado", months: +$("#apMonths").value, renew}});
    closeModal(); toast(renew ? "Acesso renovado" : "Cliente aprovado"); VIEWS.clientes(); refreshBadge(); };
}
VIEWS.clientes = async () => {
  const data = await api("/clients"); const rows = data.items; const def = data.default_months || 2;
  const pend = rows.filter(r => r.status === "pendiente").length;
  view.innerHTML = `<div class="head"><div><h1>Clientes</h1><p class="muted">Quem se cadastrou no painel do cliente. Depois que o cliente pagar, clique em <b>Aprovar</b> e escolha por quantos meses.
    Quando vence, o cliente perde o acesso e vê a mensagem para conferir a mensalidade. ${pend ? `<b>${pend} aguardando aprovação.</b>` : ""}</p></div><a class="btn" href="/" target="_blank">Abrir o painel do cliente ↗</a></div>
  ${table([["Nome", r => `<b>${esc(r.name)}</b>`], ["Telefone", r => `<a href="https://wa.me/${esc((r.phone || "").replace(/\D/g, ""))}" target="_blank">${esc(r.phone)}</a>`], ["E-mail", r => `<a href="mailto:${esc(r.email)}">${esc(r.email)}</a>`],
    ["Cadastro", r => fmtDay(r.created_at)], ["Situação", r => tag(...(CLI_ST[r.status] || [r.status, ""]))],
    ["Plano", r => r.plan_months ? `${r.plan_months} ${r.plan_months === 1 ? "mês" : "meses"}` : "—"],
    ["Vence em", r => r.expires_at ? `${fmtDay(r.expires_at)}<br><span class="muted">${daysLeft(r.expires_at)}</span>` : "—"],
    ["Indicado por", r => r.ref_name ? `${esc(r.ref_name)}<br><span class="muted">${esc(r.ref_code)}</span>` : "—"],
    ["Observação", r => `<span class="muted">${esc(r.notes || "")}</span>`],
    ["", r => `${["pendiente", "rechazado", "bloqueado"].includes(r.status) ? `<button class="btn sm primary" data-ap="${r.id}">Aprovar</button>` : ""}
      ${["aprobado", "vencido"].includes(r.status) ? `<button class="btn sm primary" data-rn="${r.id}">Renovar</button>` : ""}
      ${r.status === "pendiente" ? `<button class="btn sm" data-rj="${r.id}">Rejeitar</button>` : ""}
      ${["aprobado", "vencido"].includes(r.status) ? `<button class="btn sm" data-bl="${r.id}">Bloquear</button>` : ""}
      <button class="btn sm" data-nt="${r.id}">Observação</button> <button class="btn sm danger" data-dl="${r.id}">Excluir</button>`]], rows,
    "Nenhum cliente se cadastrou ainda. O cadastro é feito no painel do cliente (endereço principal deste servidor).")}`;
  view.onclick = async e => {
    const d = e.target.dataset; const find = id => rows.find(x => x.id == id);
    if (d.ap) return approveModal(find(d.ap), false, def);
    if (d.rn) return approveModal(find(d.rn), true, 1);
    if (d.rj && confirm("Rejeitar este cadastro?")) await api(`/clients/${d.rj}`, {method: "PATCH", body: {status: "rechazado"}});
    else if (d.bl && confirm("Bloquear este cliente? Ele perde o acesso na hora.")) await api(`/clients/${d.bl}`, {method: "PATCH", body: {status: "bloqueado"}});
    else if (d.nt) { const n = prompt("Observação (ex.: pagou 20€ por Bizum em 05/12)", find(d.nt).notes || ""); if (n === null) return; await api(`/clients/${d.nt}`, {method: "PATCH", body: {notes: n}}); }
    else if (d.dl && confirm("Excluir este cliente? Não dá para desfazer.")) await api(`/clients/${d.dl}`, {method: "DELETE"});
    else return;
    VIEWS.clientes(); refreshBadge();
  };
};

/* ------------------------------------------------------------ SERVIA Home: avisos de "já alugado" */
const OPP_ST = {alugada_auto: ["Saiu sozinho (aguardando você)", "warn"], alugada: ["Alugado (confirmado)", "bad"], arquivada: ["Arquivado", ""], nova: ["No site", "ok"]};
VIEWS.alugados = async () => {
  const d = await api("/home/reports");
  view.innerHTML = `<div class="head"><div><h1>Avisos de alugado</h1><p class="muted">Clientes que ligaram para o proprietário e avisaram que o imóvel já foi alugado.
    Cada cliente conta uma vez. Com <b>${d.threshold} avisos</b> o anúncio sai do site sozinho e fica aqui esperando você confirmar.</p></div></div>
  ${table([["Ref.", r => `<b>${r.ref}</b>`], ["Cidade", r => esc(r.ciudad)], ["Preço", r => r.price ? r.price + " €" : "—"], ["Telefone", r => esc(r.phone || "")],
    ["Anúncio", r => `<span class="muted">${esc((r.text || "").slice(0, 140))}…</span>`], ["Avisos", r => `<b>${r.reports}</b> / ${d.threshold}`],
    ["Último aviso", r => fmt(r.last_at)], ["Situação", r => tag(...(OPP_ST[r.status] || OPP_ST.nova))],
    ["", r => `${r.status !== "alugada" ? `<button class="btn sm danger" data-st="alugada" data-id="${r.id}">Confirmar alugado</button>` : ""}
      ${r.status !== "arquivada" ? `<button class="btn sm" data-st="arquivada" data-id="${r.id}">Arquivar</button>` : ""}
      ${r.status && r.status !== "nova" ? `<button class="btn sm" data-st="nova" data-id="${r.id}">Voltar ao site</button>` : ""}`]], d.items,
    "Nenhum aviso ainda. Quando um cliente clicar em \"¿Ya está alquilado?\" no anúncio, ele aparece aqui.")}`;
  view.onclick = async e => {
    const b = e.target.closest("[data-st]"); if (!b) return;
    const msg = {alugada: "Confirmar que foi alugado? O anúncio sai do site.", arquivada: "Arquivar este anúncio? Ele sai do site.", nova: "Voltar este anúncio ao site? Os avisos são zerados."}[b.dataset.st];
    if (!confirm(msg)) return;
    await api(`/home/opp/${b.dataset.id}/status`, {method: "POST", body: {status: b.dataset.st, clear_reports: b.dataset.st === "nova"}});
    toast("Feito"); VIEWS.alugados(); refreshBadge();
  };
};

/* ------------------------------------------------------------ SERVIA Home: backup do sistema inteiro */
VIEWS.backup = async () => {
  const d = await api("/home/backups");
  const mb = n => (n / 1048576).toFixed(1).replace(".", ",") + " MB";
  const dl = d.drive_last;
  view.innerHTML = `<div class="head"><div><h1>Backup do sistema inteiro</h1><p class="muted">Código, configurações, senhas (.env), banco do SERVIA Home,
    banco do SERVIA Serviços e as fotos — tudo o que precisa para recomeçar num servidor novo se este pifar.</p></div></div>
  <div class="panel">
    <h3 style="margin-top:0">1. Backup no seu computador</h3>
    <p><button class="btn primary" id="bkNow" ${d.running ? "disabled" : ""}>${d.running ? "⏳ Fazendo backup..." : "💾 Fazer backup agora"}</button>
      <span class="muted">Leva 1–3 minutos. Depois clique em <b>Baixar</b> na lista abaixo.</span></p>
    ${table([["Backup", r => `<b>${esc(r.name)}</b>`], ["Data", r => esc(r.at.replace("T", " "))], ["Tamanho", r => mb(r.size)],
      ["", r => `<a class="btn sm" href="/api/home/backups/${encodeURIComponent(r.name)}" download>⬇️ Baixar</a>`]], d.items,
      "Nenhum backup ainda. Clique em \"Fazer backup agora\".")}
    <p class="muted">O servidor guarda as últimas 7 cópias. Backup automático: <b>todo dia às ${esc(d.time)}</b> (horário da Espanha)
      — <label><input type="checkbox" id="bkAuto" ${d.auto ? "checked" : ""}> ligado</label></p>
  </div>
  <div class="panel">
    <h3 style="margin-top:0">2. Cópia online no Google Drive</h3>
    <p>Situação: ${d.drive_url ? (dl ? (dl.ok ? `✅ último envio ${esc((dl.at || "").slice(0, 16).replace("T", " "))} (${dl.parts} parte(s))` : `❌ falhou: ${esc(dl.error || "")}`) : "ligado, ainda sem envio") : "<b>não configurado</b>"}</p>
    <p>Pasta no Drive: <b>claude / SERVIA Home Backup / Backup do sistema inteiro</b> — cada backup numa pasta com a data e a hora; ficam os 7 últimos.</p>
    <details ${d.drive_url ? "" : "open"}><summary><b>Como ligar (uma vez só, 5 minutos)</b></summary>
      <ol>
        <li>Abra <a href="https://script.google.com/home/projects/create" target="_blank" rel="noopener">script.google.com</a> com a sua conta Google e clique em <b>Novo projeto</b>.</li>
        <li>Apague o que estiver escrito, clique em <b>Copiar código</b> aqui embaixo e cole lá. Salve (💾).</li>
        <li>Escolha a função <b>testar</b> no topo e clique em <b>▶ Executar</b>. O Google vai pedir permissão: clique em <b>Revisar permissões</b> → sua conta → <b>Avançado</b> → <b>Acessar (não seguro)</b> → <b>Permitir</b>. (É o seu próprio script.)</li>
        <li>Clique em <b>Implantar → Nova implantação</b> → engrenagem ⚙️ → <b>App da Web</b>. Em "Executar como": <b>Eu</b>. Em "Quem pode acessar": <b>Qualquer pessoa</b>. Clique em <b>Implantar</b>.</li>
        <li>Copie o <b>URL do app da Web</b> (começa com https://script.google.com/macros/...) e cole aqui embaixo. Clique em <b>Salvar</b>.</li>
      </ol>
      <p><button class="btn sm" id="bkCopy">📋 Copiar código</button></p>
      <textarea id="bkScript" readonly style="width:100%;height:140px;font:12px monospace">${esc(d.script)}</textarea>
    </details>
    <p style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><input id="bkUrl" placeholder="https://script.google.com/macros/s/.../exec" value="${esc(d.drive_url)}" style="flex:1;min-width:280px">
      <button class="btn" id="bkSave">Salvar</button>
      ${d.drive_url ? `<button class="btn" id="bkSend" ${d.running ? "disabled" : ""}>☁️ Fazer backup e enviar agora</button>` : ""}</p>
  </div>
  <div class="panel">
    <h3 style="margin-top:0">Checagem diária dos anúncios</h3>
    <p>Às <b>${esc(d.check_time)}</b> (Espanha) o robô confere se os anúncios ainda estão no ar e tira do site os que saíram.
      Situação: <b>${d.check_enabled ? "ligada" : "desligada (ativar junto com as rodadas)"}</b>.</p>
  </div>`;
  const refresh = () => setTimeout(() => VIEWS.backup(), 400);
  $("#bkNow").onclick = async () => { await api("/home/backup_now", {method: "POST", body: {drive: false}}); toast("Backup começou — leva 1 a 3 minutos"); poll(); refresh(); };
  if ($("#bkSend")) $("#bkSend").onclick = async () => { await api("/home/backup_now", {method: "POST", body: {drive: true}}); toast("Backup começou e vai para o Drive"); poll(); refresh(); };
  $("#bkAuto").onchange = async e => { await api("/home/backup_config", {method: "POST", body: {auto: e.target.checked}}); toast("Salvo"); };
  $("#bkSave").onclick = async () => {
    try { await api("/home/backup_config", {method: "POST", body: {drive_url: $("#bkUrl").value}}); toast("Salvo"); refresh(); }
    catch (e) { toast(e.message || "Link inválido"); }
  };
  $("#bkCopy").onclick = async () => { try { await navigator.clipboard.writeText(d.script); } catch { $("#bkScript").select(); document.execCommand("copy"); } toast("Código copiado"); };
  function poll() {
    const t = setInterval(async () => {
      if (!location.hash.includes("backup") && document.querySelector("#bkNow") == null) return clearInterval(t);
      const x = await api("/home/backups");
      if (!x.running) { clearInterval(t); VIEWS.backup(); }
    }, 5000);
  }
  if (d.running) poll();
};

/* ------------------------------------------------------------ segurança: trocar senha, bloqueio, alertas */
/* ------------------------------------------------------------ SERVIA Home: convites (indicadores) */
VIEWS.convites = async () => {
  const rows = (await api("/convites")).items;
  const ativos = rows.filter(r => r.active), arq = rows.filter(r => !r.active);
  const cols = arch => [["Indicador", r => `<b>${esc(r.name)}</b><br><span class="muted">${esc(r.email || "")}</span>`],
    ["Código / link", r => `<b>${esc(r.code)}</b><br><span class="muted">${esc(r.link)}</span>${arch ? "" : `<br><button class="btn sm" data-cp="${r.id}">📋 Copiar link</button>`}`],
    ["Cadastros", r => `<b>${r.cadastros}</b>`],
    ["Pontos", r => `<b style="font-size:1.2em">${r.points}</b>${r.last_reset_at ? `<br><span class="muted">zerado em ${fmtDay(r.last_reset_at)}</span>` : ""}`],
    ["Total aprovados", r => `<b>${r.total}</b><br><span class="muted">nunca zera</span>`],
    ["", r => `<button class="btn sm" data-ls="${r.id}">👥 Ver indicados</button>
      ${arch ? `<button class="btn sm" data-ra="${r.id}">Reativar</button>`
             : `<button class="btn sm" data-z="${r.id}">Zerar pontos</button> <button class="btn sm" data-ar="${r.id}">Arquivar</button>`}
      <button class="btn sm danger" data-ex="${r.id}">Excluir</button>`]];
  view.innerHTML = `<div class="head"><div><h1>🎟️ Convites</h1><p class="muted">Cadastre quem vai indicar clientes. Cada um ganha um código e um link (serviahome.com/invite/CÓDIGO).
    Quem entra pelo link já encontra o código preenchido no cadastro (fica guardado 60 dias); quem não usou o link pode digitar o código.
    Cada cliente indicado que você <b>aprovar</b> soma <b>+1 ponto</b> para o indicador.</p></div><button class="btn primary" id="rfAdd">+ Novo indicador</button></div>
  ${table(cols(false), ativos, "Nenhum indicador ainda. Clique em “+ Novo indicador”.")}
  ${arq.length ? `<h3 style="margin-top:24px">Arquivados <span class="muted">(link desativado, números guardados)</span></h3>${table(cols(true), arq)}` : ""}`;
  $("#rfAdd").onclick = () => {
    modal(`<h2>Novo indicador</h2>
      <div class="form" style="display:grid;gap:10px">
        <label>Nome do indicador<input id="rfName" placeholder="Anderson Silva"></label>
        <label>E-mail do indicador<input id="rfEmail" type="email" placeholder="anderson@gmail.com"></label>
        <label>Código (você escolhe)<input id="rfCode" placeholder="Anderson10"></label>
        <p class="muted" id="rfPrev" style="margin:0"></p></div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">Cancelar</button><button class="btn primary" id="rfOk">Criar</button></div>`);
    const norm = v => (v || "").replace(/[^A-Za-z0-9_-]/g, "");
    const prev = () => { const c = norm($("#rfCode").value); $("#rfPrev").innerHTML = c ? `Link: <b>serviahome.com/invite/${esc(c)}</b>` : "Só letras, números, _ e -. Fica como você escrever; na hora de usar, maiúscula ou minúscula tanto faz."; };
    $("#rfCode").oninput = prev; prev();
    $("#rfName").oninput = () => { if (!$("#rfCode").dataset.touched) { $("#rfCode").value = norm(($("#rfName").value.split(" ")[0] || "")); prev(); } };
    $("#rfCode").onkeydown = () => { $("#rfCode").dataset.touched = 1; };
    $("#rfOk").onclick = async () => {
      try { await api("/convites", {method: "POST", body: {name: $("#rfName").value, email: $("#rfEmail").value, code: $("#rfCode").value}}); }
      catch { return; }
      closeModal(); toast("✅ Indicador criado"); VIEWS.convites();
    };
  };
  view.onclick = async e => {
    const d = e.target.dataset; const r = rows.find(x => x.id == (d.cp || d.ls || d.z || d.ar || d.ra || d.ex));
    if (!r) return;
    if (d.cp) { try { await navigator.clipboard.writeText(r.link); toast("Link copiado: " + r.link); } catch { prompt("Copie o link:", r.link); } return; }
    if (d.ls) {
      const x = await api(`/convites/${r.id}`);
      const st = c => c.status === "aprobado" || c.ref_counted ? "✅ aprovado" : c.status === "pendiente" ? "⏳ aguardando" : esc(c.status);
      modal(`<h2>Indicados por ${esc(r.name)} <span class="muted">(${esc(r.code)})</span></h2>
        <p class="muted">${x.items.length} cadastro(s) · ${r.total} aprovado(s) no total · ${r.points} ponto(s) atuais</p>
        ${table([["#", (c) => x.items.indexOf(c) + 1], ["E-mail", c => esc(c.email)], ["Cadastro", c => fmtDay(c.created_at)], ["Situação", st]], x.items, "Ninguém se cadastrou com esse código ainda.")}
        <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">Fechar</button></div>`);
      return;
    }
    if (d.z && !confirm(`Zerar os pontos de ${r.name}? Hoje: ${r.points} ponto(s).\n(Use depois de pagar. O total de aprovados continua guardado.)`)) return;
    if (d.ar && !confirm(`Arquivar ${r.name}? O código ${r.code} e o link param de funcionar. Os números ficam guardados.`)) return;
    if (d.ex && !confirm(`EXCLUIR ${r.name} de vez? Não dá para desfazer.\nOs clientes que ele indicou continuam, mas perdem o "indicado por". Se só parou de trabalhar, use Arquivar.`)) return;
    await api(`/convites/${r.id}`, {method: "POST", body: {action: d.z ? "zerar" : d.ar ? "arquivar" : d.ex ? "excluir" : "reativar"}});
    toast("OK"); VIEWS.convites();
  };
};

VIEWS.seguranca = async () => {
  const d = await api("/security");
  view.innerHTML = `<div class="head"><div><h1>🔒 Segurança</h1><p class="muted">Senha do painel, bloqueio de quem erra a senha e alertas por e-mail.</p></div></div>
  <div class="panel" style="max-width:520px">
    <h3 style="margin-top:0">Trocar a minha senha</h3>
    <form id="pwForm" class="form" style="display:grid;gap:10px">
      <label>Senha atual<input type="password" name="current" autocomplete="current-password" required></label>
      <label>Nova senha<input type="password" name="new" autocomplete="new-password" required></label>
      <label>Repita a nova senha<input type="password" name="confirm" autocomplete="new-password" required></label>
      <p class="muted" style="margin:0">Mínimo 10 caracteres, com letras, números e um símbolo (ex.: ! @ # $). Os outros navegadores onde você está logado saem e precisam entrar com a senha nova.</p>
      <p><button class="btn primary">Trocar senha</button></p>
    </form>
  </div>
  <div class="panel">
    <h3 style="margin-top:0">Proteção contra quem tenta adivinhar a senha</h3>
    <p>Errou a senha <b>${d.max_tries} vezes</b> → aquele endereço fica <b>bloqueado por ${d.lock_min} minutos</b> e vai um alerta para:
      <b>${d.alert_emails.map(esc).join("</b> e <b>")}</b>.</p>
    <p>Envio dos alertas por e-mail: ${d.email_ok ? "✅ ligado" : "⏳ ainda não configurado (os alertas ficam no Histórico até ligar o envio)"}</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0">
      <input id="rsKey" type="password" placeholder="Cole aqui a chave do Resend (começa com re_)" style="flex:1;min-width:260px" autocomplete="off">
      <button class="btn" id="rsSave">Salvar e mandar e-mail de teste</button></div>
    ${d.locked.length ? `<p><b>Bloqueados agora:</b> ${d.locked.map(l => esc(l.who.replace("ip:", "endereço ").replace("user:", "usuário ")) + " até " + esc(fmt(l.until))).join(", ")}</p>` : "<p class='muted'>Ninguém bloqueado agora.</p>"}
  </div>`;
  $("#rsSave").onclick = async () => {
    const k = $("#rsKey").value.trim(); if (!k) return toast("Cole a chave primeiro");
    try {
      const r = await api("/security/email_key", {method: "POST", body: {key: k, test: true}});
      toast(r.ok ? "✅ Salvo — confira o e-mail de teste" : "Salvo, mas o teste falhou (veja o Histórico)"); VIEWS.seguranca();
    } catch {}
  };
  $("#pwForm").onsubmit = async e => {
    e.preventDefault();
    const f = new FormData(e.target);
    try {
      await api("/me/password", {method: "POST", body: {current: f.get("current"), new: f.get("new"), confirm: f.get("confirm")}});
      toast("✅ Senha trocada"); e.target.reset();
    } catch {}
  };
};

window.closeModal = closeModal;
setupMode().then(boot);
