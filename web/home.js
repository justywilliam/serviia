/* SERVIIA Home — painel simples de anúncios de aluguel */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const TIPOS = [["", "Todos os tipos"], ["home-quarto", "Quartos"], ["home-estudio", "Estúdios"], ["home-1", "1 quarto"],
  ["home-2", "2 quartos"], ["home-3", "3 quartos"], ["home-4", "4+ quartos"], ["home-outros", "Piso/casa (sem nº)"]];
const TIPO = Object.fromEntries(TIPOS);
let F = {page: 1}, TAB = "list";
const fmt = iso => iso ? new Date(iso).toLocaleString("pt-BR", {timeZone: "Europe/Madrid", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}) : "—";
function toast(m) { const t = $("#toast"); t.textContent = m; t.classList.remove("hidden"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.add("hidden"), 3000); }
async function api(path, opt = {}) {
  const r = await fetch("/api" + path, {method: opt.method || "GET", headers: {"Content-Type": "application/json"}, body: opt.body ? JSON.stringify(opt.body) : undefined});
  if (r.status === 401) { location.href = "/"; throw new Error("login"); }
  const d = await r.json(); if (!r.ok) { toast(d.error || "Erro"); throw new Error(d.error); } return d;
}
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== "" && v != null));

async function engine() {
  const s = await api("/engine/status");
  $("#eng").textContent = {rodando: "🟢 rodando", pausado: "🟡 pausado", parado: "⚪ parado"}[s.state] || s.state;
}
$$("[data-eng]").forEach(b => b.onclick = async () => { await api("/engine/" + b.dataset.eng, {method: "POST", body: {}}); toast("OK"); engine(); });
$$(".tabs a").forEach(a => a.onclick = () => { TAB = a.dataset.tab; $$(".tabs a").forEach(x => x.classList.toggle("on", x === a)); render(); });

async function kpis() {
  const s = await api("/stats?module=home");
  const ph = await api("/opportunities?module=home&only_phone=1&size=1");
  $("#kpis").innerHTML = [[s.total, "Anúncios no total"], [s.today, "Encontrados hoje"], [s.unseen, "Novos não vistos"],
    [ph.total, "Com telefone"], [s.by_freshness.hoje, "Publicados hoje"]].map(([v, l]) => `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");
  return s;
}

async function renderList() {
  const s = await kpis();
  $("#body").innerHTML = `<div class="hfilters">
    <input id="fq" placeholder="Buscar no texto…" value="${esc(F.q || "")}">
    <select id="fcategory">${TIPOS.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select>
    <select id="flocation"><option value="">Todas as zonas</option>${s.by_location.map(l => `<option>${esc(l.k)}</option>`).join("")}</select>
    <input id="fprice_max" type="number" placeholder="Preço máx. €" value="${esc(F.price_max || "")}">
    <select id="ffreshness"><option value="recentes">Últimos 3 dias</option><option value="hoje">Hoje</option><option value="ontem">Ontem</option></select>
    <label class="row" style="color:var(--ink)"><input type="checkbox" id="fonly_phone" style="width:auto" ${F.only_phone ? "checked" : ""}> Só com telefone</label>
  </div><div id="list"></div>`;
  for (const k of ["category", "location", "freshness"]) $("#f" + k).value = F[k] || "";
  const upd = () => { F = {page: 1, q: $("#fq").value, category: $("#fcategory").value, location: $("#flocation").value,
    price_max: $("#fprice_max").value, freshness: $("#ffreshness").value || "recentes", only_phone: $("#fonly_phone").checked ? "1" : ""}; loadList(); };
  $$("#body select, #fonly_phone, #fprice_max").forEach(e => e.onchange = upd);
  let t; $("#fq").oninput = () => { clearTimeout(t); t = setTimeout(upd, 350); };
  loadList();
}

async function loadList() {
  const d = await api("/opportunities?" + new URLSearchParams(clean({...F, module: "home", size: 30, order: "recentes"})));
  const pages = Math.max(1, Math.ceil(d.total / d.size));
  $("#list").innerHTML = `<p class="muted">${d.total} anúncios</p>` + (d.items.map(o => {
    const tel = o.phone ? o.phone.replace(/\s/g, "") : "";
    return `<div class="hcard ${o.seen ? "" : "unseen"}">
      <div class="htop"><div><b>${esc(TIPO[o.category_slug] || "Aluguel")}</b>${o.rooms ? ` · ${o.rooms} quartos` : ""} · ${esc(o.location_name || "zona não informada")}
        <div class="muted" style="font-size:12px">${esc(o.platform)} · publicado ${fmt(o.published_at)} · encontrado ${fmt(o.discovered_at)}${o.author_name ? " · " + esc(o.author_name) : ""}</div></div>
        <div class="hprice">${o.price ? o.price + " €" : "—"}</div></div>
      <div class="htext" id="t${o.id}">${esc(o.text)}</div>
      <div class="hacts">
        ${o.text.length > 300 ? `<a data-more="${o.id}">ver texto completo</a>` : ""}
        ${tel ? `<a class="btn sm" href="tel:${esc(tel)}">📞 ${esc(o.phone)}</a><a class="btn sm" target="_blank" rel="noopener" href="https://wa.me/${esc(tel.replace("+", ""))}">WhatsApp</a>` : ""}
        ${o.author_url ? `<a class="btn sm" target="_blank" rel="noopener" href="${esc(o.author_url)}">👤 Perfil</a>` : ""}
        ${o.url && o.url.startsWith("http") ? `<a class="btn sm" target="_blank" rel="noopener" href="${esc(o.url)}">🔗 Anúncio</a>` : ""}
        <span style="flex:1"></span><button class="btn sm" data-bad="${o.id}" title="Não é anúncio de aluguel — o robô aprende">👎</button>
      </div></div>`; }).join("") || `<div class="card muted">Nenhum anúncio ainda. Deixe o robô rodando — eles aparecem conforme os grupos e portais são lidos.</div>`) +
    `<div class="pager"><button class="btn sm" id="pp" ${d.page <= 1 ? "disabled" : ""}>‹</button> ${d.page}/${pages} <button class="btn sm" id="pn" ${d.page >= pages ? "disabled" : ""}>›</button></div>`;
  $("#pp").onclick = () => { F.page--; loadList(); }; $("#pn").onclick = () => { F.page++; loadList(); };
  $("#list").onclick = async e => {
    if (e.target.dataset.more) { $("#t" + e.target.dataset.more).classList.toggle("open"); }
    if (e.target.dataset.bad) { await api(`/opportunities/${e.target.dataset.bad}/feedback`, {method: "POST", body: {label: "ruim"}}); toast("Removido. O robô vai barrar parecidos."); loadList(); }
  };
  // marca como vistos os que apareceram
  d.items.filter(o => !o.seen).forEach(o => api("/opportunities/" + o.id).catch(() => {}));
}

async function renderSources() {
  $("#kpis").innerHTML = "";
  const [srcs, groups] = await Promise.all([api("/sources"), api("/fb_groups")]);
  const hs = srcs.filter(s => s.module === "home"), hg = groups.filter(g => g.module === "home");
  const wa = hs.find(s => (s.config || {}).platform === "whatsapp");
  $("#body").innerHTML = `
  <div class="card" style="margin-bottom:14px"><h2>WhatsApp (grupos)</h2>
    <p class="muted">Fica <b>${wa && wa.active ? "LIGADO" : "DESLIGADO"}</b>. Para usar: deixe o WhatsApp Web (web.whatsapp.com) logado no Chrome da extensão, escreva abaixo o nome exato de cada grupo (um por linha) e ligue.</p>
    <textarea id="waGroups" placeholder="Alquiler Alicante&#10;Pisos Elche">${esc(((wa && wa.config.groups) || []).join("\n"))}</textarea>
    <div class="row" style="margin-top:8px"><button class="btn" id="waSave">Salvar grupos</button><button class="btn ${wa && wa.active ? "danger" : "primary"}" id="waTog">${wa && wa.active ? "Desligar WhatsApp" : "Ligar WhatsApp"}</button></div></div>
  <div class="card" style="margin-bottom:14px"><h2>Portais e sites (${hs.filter(s => s.config.platform !== "whatsapp").reduce((a, s) => a + (s.config.urls || []).length, 0)} buscas)</h2>
    ${hs.filter(s => s.config.platform !== "whatsapp").map(s => `<p class="muted">${esc(s.notes || "")}</p><textarea data-urls="${s.id}" style="min-height:160px">${esc((s.config.urls || []).join("\n"))}</textarea>
      <div class="row" style="margin-top:8px"><button class="btn" data-saveurls="${s.id}">Salvar buscas</button></div>`).join("")}</div>
  <div class="card"><h2>Grupos do Facebook (${hg.length})</h2>
    ${hg.map(g => `<div class="row" style="justify-content:space-between;border-bottom:1px solid var(--line);padding:6px 0">
      <span><a href="${esc(g.url)}" target="_blank" rel="noopener">${esc(g.name)}</a> <span class="tag">${esc(g.region || "")}</span></span>
      <button class="btn sm" data-gtog="${g.id}" data-on="${g.active}">${g.active ? "Ligado" : "Desligado"}</button></div>`).join("")}
    <div class="row" style="margin-top:10px"><input id="gUrl" placeholder="Link do grupo do Facebook"><input id="gName" placeholder="Nome"><select id="gReg" style="width:auto"><option>Alicante</option><option>Elche</option><option>Torrevieja</option></select><button class="btn primary" id="gAdd">Adicionar</button></div></div>`;
  $("#waSave").onclick = async () => { await api("/sources/" + wa.id, {method: "PATCH", body: {config: {...wa.config, groups: $("#waGroups").value.split("\n").map(x => x.trim()).filter(Boolean)}}}); toast("Grupos salvos"); };
  $("#waTog").onclick = async () => { await api("/sources/" + wa.id, {method: "PATCH", body: {active: wa.active ? 0 : 1, status: wa.active ? "identificado" : "em_analise"}}); renderSources(); };
  $$("[data-saveurls]").forEach(b => b.onclick = async () => { const s = hs.find(x => x.id == b.dataset.saveurls);
    await api("/sources/" + s.id, {method: "PATCH", body: {config: {...s.config, urls: $(`[data-urls="${s.id}"]`).value.split("\n").map(x => x.trim()).filter(Boolean)}}}); toast("Buscas salvas"); });
  $$("[data-gtog]").forEach(b => b.onclick = async () => { await api("/fb_groups/" + b.dataset.gtog, {method: "PATCH", body: {active: b.dataset.on == "1" ? 0 : 1}}); renderSources(); });
  $("#gAdd").onclick = async () => { const url = $("#gUrl").value.trim(); if (!url) return;
    await api("/fb_groups", {method: "POST", body: {name: $("#gName").value || url, url, region: $("#gReg").value, membership: "terceiro", active: 1, module: "home"}}); renderSources(); };
}

function render() { (TAB === "list" ? renderList : renderSources)(); }
F.freshness = "recentes";
engine(); render(); setInterval(engine, 15000);
