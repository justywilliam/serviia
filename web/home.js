/* SERVIIA Home — painel de anúncios de aluguel */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const SECTOR_ICON = {"home-quarto": "🛏️", "home-estudio": "🏠", "home-1": "1️⃣", "home-2": "2️⃣", "home-3": "3️⃣", "home-4": "4️⃣", "home-outros": "🏢"};
const SHORT = {"home-quarto": "Quarto", "home-estudio": "Estúdio", "home-1": "Piso · 1 quarto", "home-2": "Piso · 2 quartos",
  "home-3": "Piso · 3 quartos", "home-4": "Piso · 4+ quartos", "home-outros": "Piso / casa"};
let F = {category: "", city: "", term: "", freshness: "semana", order: "recentes", page: 1};
// no robô separado do SERVIA Home esta página fica em /admin/anuncios
const SH = location.pathname.startsWith("/admin");
const BASE = SH ? "/admin" : "/";
if (SH) {
  document.title = "SERVIA Home — Anúncios encontrados";
  const lg = document.querySelector(".logo");
  if (lg) lg.innerHTML = `<img src="/static/img/servia-home-logo-900.png" alt="SERVIA Home" style="height:40px"><div class="tagline">22 cidades · só particulares · só com telefone · rodadas às 9h, 15h e 20h</div>`;
  const back = document.querySelector('a.ebtn.ghost[href="/"]'); if (back) { back.href = "/admin"; back.textContent = "Painel do administrador ↗"; }
  $("#onlyHome").textContent = "▶ Fazer uma rodada agora";
  $("#onlyHome").title = "O robô lê agora todos os portais e grupos (fora dos horários 9h/15h/20h)";
  $("#clearNoPhone").classList.add("hidden");
  $(".toolbar").insertAdjacentHTML("beforeend", `<input id="fref" placeholder="Ref. (ex.: 11815)" style="width:150px" inputmode="numeric">
    <select id="flista"><option value="">Todos (com e sem telefone)</option><option value="0">📞 Com telefone</option><option value="1">🔗 Terceiros (sem telefone)</option></select>
    <label class="chk"><input type="checkbox" id="farch"> Arquivados / alugados / em revisão</label>`);
}
let SUMMARY = null;

function toast(m) { const t = $("#toast"); t.textContent = m; t.classList.remove("hidden"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.add("hidden"), 3000); }
async function api(path, opt = {}) {
  const r = await fetch("/api" + path, {method: opt.method || "GET", headers: {"Content-Type": "application/json"}, body: opt.body ? JSON.stringify(opt.body) : undefined});
  if (r.status === 401) { location.href = BASE; throw new Error("login"); }
  const d = await r.json(); if (!r.ok) { toast(d.error || "Erro"); throw new Error(d.error); } return d;
}
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== "" && v != null));
function ago(iso) {
  if (!iso) return "data não informada";
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return `há ${Math.max(1, m)} min`; if (m < 1440) return `há ${Math.round(m / 60)} h`;
  const d = Math.round(m / 1440); return d === 1 ? "ontem" : `há ${d} dias`;
}
const cityOf = loc => loc || "";

/* ---------- robô: só o botão do teste (os controles ficam no painel do SERVIIA) ---------- */
async function engine() {
  if (SH) {
    try {
      const m = await api("/engine/status");
      const st = {rodando: "🟢 rodando", pausado: "🟡 pausado", parado: "⚪ aguardando o próximo horário"}[m.state] || m.state;
      const nx = m.next_slot ? new Date(m.next_slot).toLocaleString("pt-BR", {timeZone: "Europe/Madrid", weekday: "short", hour: "2-digit", minute: "2-digit"}) : "—";
      const caps = Object.keys(m.captcha_sites || {});
      $("#eng").textContent = `Robô ${st}${m.state === "rodando" ? " · " + m.pending + " na fila" : " · próxima rodada: " + nx + " (Espanha)"}${caps.length ? " · ⚠️ captcha em " + caps.join(", ") + ": abra o site e resolva" : ""}`;
      $("#onlyHome").classList.toggle("hidden", m.state === "rodando");
      $("#backAll").classList.add("hidden");
      $("#engStart").classList.toggle("hidden", m.state !== "pausado");
      $("#engPause").classList.toggle("hidden", m.state !== "rodando");
      $("#engStop").classList.toggle("hidden", m.state === "parado");
    } catch {}
    return;
  }
  try {
    const m = await api("/run_mode");
    const only = m.run_modules.length === 1 && m.run_modules[0] === "home";
    const st = {rodando: "🟢 rodando", pausado: "🟡 pausado", parado: "⚪ parado"}[m.state] || m.state;
    $("#eng").textContent = only ? `Buscando só aluguéis · ${st}${m.pending ? " · " + m.pending + " tarefas na fila" : ""}` : `Modo completo (Serviços + Home) · ${st}`;
    $("#onlyHome").classList.toggle("hidden", only && m.state === "rodando");
    $("#backAll").classList.toggle("hidden", !only);
    $("#engStart").classList.toggle("hidden", m.state === "rodando");
    $("#engPause").classList.toggle("hidden", m.state !== "rodando");
    $("#engStop").classList.toggle("hidden", m.state === "parado");
  } catch {}
}
$("#onlyHome").onclick = async () => {
  if (SH) { await api("/home/run_now", {method: "POST", body: {}}); kick(); toast("Rodada começando: primeiro os portais, depois os grupos"); engine(); return; }
  await api("/home/only", {method: "POST", body: {on: true}});
  kick();
  toast(document.documentElement.dataset.serviiaExt ? "Robô começando agora: primeiro os sites, depois os grupos"
        : "Robô começa em até 1 minuto (atualize a extensão para começar na hora)"); engine();
};
const kick = () => window.postMessage({serviia: "kick"}, location.origin);   // a extensão começa na hora
async function ctl(act, msg) { await api("/engine/" + act, {method: "POST", body: {}}); if (act === "start") kick(); toast(msg); engine(); }
$("#engStart").onclick = () => ctl("start", "Robô continuando");
$("#engPause").onclick = () => ctl("pause", "Robô pausado (guarda a posição)");
$("#engStop").onclick = () => { if (confirm("Parar o robô? Ele entrega o que já leu e descarta o resto da rodada.")) ctl("stop", "Robô parado"); };
$("#clearNoPhone").onclick = async () => {
  if (!confirm("Apagar TODOS os anúncios do Home que estão sem telefone? Não dá para desfazer (o robô pode achá-los de novo, agora com o número).")) return;
  const r = await api("/home/clear_nophone", {method: "POST", body: {}});
  toast(`${r.deleted} anúncios sem telefone apagados`);
  location.reload();
};
$("#backAll").onclick = async () => {
  if (!confirm("Voltar a buscar Serviços + Home?")) return;
  await api("/home/only", {method: "POST", body: {on: false}}); toast("Modo completo ligado"); engine();
};

/* ---------- menu lateral ---------- */
function navItem(label, n, on, data) {
  return `<a class="sec ${on ? "on" : ""}" ${Object.entries(data).map(([k, v]) => `data-${k}="${esc(v)}"`).join(" ")}><span>${label}</span><span class="n">${n}</span></a>`;
}
function renderSide() {
  const s = SUMMARY;
  $("#sectors").innerHTML = navItem("📋 Todos", s.total, !F.category, {cat: ""}) +
    s.categories.map(c => navItem(`${SECTOR_ICON[c.slug]} ${esc(c.name)}`, c.n, F.category === c.slug, {cat: c.slug})).join("");
  $("#cities").innerHTML = navItem("Todas", s.total, !F.city, {city: ""}) + (s.city_list
    ? s.city_list.map(c => navItem(esc(c.label), c.n, F.city === c.name, {city: c.name})).join("")
    : Object.entries(s.cities).map(([c, n]) => navItem(c, n, F.city === c, {city: c})).join(""));
  $("#terms").innerHTML = navItem("Todos", s.total, !F.term, {term: ""}) +
    navItem("Longa duração", s.terms.longa || 0, F.term === "longa", {term: "longa"}) + navItem("Temporada", s.terms.temporada || 0, F.term === "temporada", {term: "temporada"});
  $$(".side [data-cat]").forEach(a => a.onclick = () => { F.category = a.dataset.cat; F.page = 1; showList(); });
  $$(".side [data-city]").forEach(a => a.onclick = () => { F.city = a.dataset.city; F.page = 1; showList(); });
  $$(".side [data-term]").forEach(a => a.onclick = () => { F.term = a.dataset.term; F.page = 1; showList(); });
}

/* ---------- lista ---------- */
async function showList() {
  $("#viewList").classList.remove("hidden"); $("#viewSources").classList.add("hidden");
  SUMMARY = await api("/home/summary?" + new URLSearchParams(clean({freshness: F.freshness})));
  renderSide();
  $("#stats").innerHTML = [[SUMMARY.total, "Anúncios (período)"], [SUMMARY.today, "Encontrados hoje"], [SUMMARY.unseen, "Ainda não vistos"], [SUMMARY.with_phone, "Com telefone"]]
    .map(([v, l]) => `<div class="stat"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");
  const sec = SUMMARY.categories.find(c => c.slug === F.category);
  $("#title").textContent = (sec ? sec.name : "Todos os anúncios") + (F.city ? ` · ${F.city}` : "") + (F.term === "temporada" ? " · temporada" : F.term === "longa" ? " · longa duração" : "");
  loadGrid();
}

async function loadGrid() {
  const d = await api("/opportunities?" + new URLSearchParams(clean({module: "home", size: 24, page: F.page, order: F.order, freshness: F.freshness,
    category: F.category, city: F.city, term: F.term, q: F.q, price_min: F.price_min, price_max: F.price_max, only_phone: F.only_phone,
    ref: F.ref, archived: F.archived, third_party: F.third_party, ...(F.ref || F.archived ? {freshness: ""} : {})})));
  $("#count").textContent = `${d.total} anúncio${d.total === 1 ? "" : "s"}`;
  $("#grid").innerHTML = d.items.map(card).join("") ||
    `<div class="empty"><div style="font-size:30px">🏠</div><b>Nenhum anúncio aqui ainda</b><br>Deixe o robô rodando: os anúncios aparecem conforme os grupos e portais são lidos.</div>`;
  const pages = Math.max(1, Math.ceil(d.total / d.size));
  $("#pager").innerHTML = pages > 1 ? `<button class="ebtn" id="pp" ${F.page <= 1 ? "disabled" : ""}>‹ Anterior</button><span class="muted">página ${F.page} de ${pages}</span><button class="ebtn" id="pn" ${F.page >= pages ? "disabled" : ""}>Próxima ›</button>` : "";
  if ($("#pp")) { $("#pp").onclick = () => { F.page--; loadGrid(); scrollTo(0, 0); }; $("#pn").onclick = () => { F.page++; loadGrid(); scrollTo(0, 0); }; }
  d.items.filter(o => !o.seen).forEach(o => api("/opportunities/" + o.id).catch(() => {}));  // marca como visto
}

function card(o) {
  const tel = (o.phone || "").replace(/\s/g, "");
  const kind = o.category_slug === "home-quarto" ? "quarto" : o.category_slug === "home-estudio" ? "estudio" : "piso";
  const name = o.author_name || (o.platform === "facebook" ? "Anunciante do Facebook" : o.platform);
  const src = o.platform === "facebook" ? `Facebook${o.source_label ? " · " + o.source_label : ""}` : o.platform === "whatsapp" ? `WhatsApp${o.source_label ? " · " + o.source_label : ""}` : o.platform;
  const long = (o.text || "").length > 380;
  return `<article class="card ${o.seen ? "" : "new"}">
    <div class="c-head">
      <div>
        <div class="badges"><span class="b ${kind}">${SECTOR_ICON[o.category_slug] || ""} ${esc(SHORT[o.category_slug] || "Aluguel")}</span>
          ${o.rental_term === "temporada" ? `<span class="b temp">Temporada</span>` : ""}${o.seen ? "" : `<span class="b novo">Novo</span>`}</div>
        <div class="c-where">📍 ${esc(o.location_name || cityOf(o.location_name))}${o.ref ? ` <span class="muted" style="font-weight:600;font-size:12px">· Ref. ${o.ref}</span>` : ""}${o.location_name && cityOf(o.location_name) !== o.location_name ? `, ${cityOf(o.location_name)}` : ""}</div>
        <div class="c-meta">🕒 publicado ${ago(o.published_at || o.discovered_at)}${o.rooms && kind !== "quarto" ? ` · ${o.rooms} quarto${o.rooms > 1 ? "s" : ""}` : ""}${o.rooms && kind === "quarto" ? ` · piso de ${o.rooms} quartos` : ""}</div>
      </div>
      <div class="price">${o.price ? `<div class="v">${o.price.toLocaleString("es-ES")} €</div><div class="u">${o.rental_term === "temporada" ? "por mês · temporada" : "por mês"}</div>` : `<div class="none">preço<br>não informado</div>`}</div>
    </div>
    ${(o.images || []).length ? `<div style="display:grid;grid-template-columns:repeat(${Math.min(2, o.images.length)},1fr);gap:6px;margin:8px 0">${o.images.slice(0, 2).map(u => `<a href="${esc(u)}" target="_blank"><img src="${esc(u)}" loading="lazy" style="width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:10px;display:block" onerror="this.parentNode.remove()"></a>`).join("")}</div>` : ""}
    ${o.status === "revisao" ? `<div class="nophone" style="margin:6px 0">⚠️ Em revisão: o anúncio saiu do ar no site de origem (alugado ou retirado)</div>` : ""}
    <div class="c-text ${long ? "long" : ""}" id="t${o.id}">${esc(o.text)}</div>
    ${long ? `<a class="more" data-more="${o.id}">Ver texto completo ▾</a>` : ""}
    <div class="contact">
      <div class="who"><div class="avatar">${esc((name || "?").trim()[0] || "?").toUpperCase()}</div>
        <div><div class="nm">${esc(name)}</div><div class="src">${esc(src)}</div></div></div>
      <div class="cbtns">
        ${tel ? `<a class="cb call" href="tel:${esc(tel)}">📞 ${esc(o.phone)}</a><a class="cb wa" target="_blank" rel="noopener" href="https://wa.me/${esc(tel.replace("+", ""))}">WhatsApp</a>`
              : `<span class="nophone">${o.third_party ? "🔗 Terceiros: sem telefone, o cliente vê o link" : "Sem telefone no anúncio"}</span>`}
        ${SH && o.third_party && o.url ? `<a class="cb" target="_blank" rel="noopener" href="${esc(o.url)}">🔗 Ver anúncio</a>` : ""}
        ${!SH && o.author_url ? `<a class="cb" target="_blank" rel="noopener" href="${esc(o.author_url)}">👤 Perfil</a>` : ""}
        ${!SH && o.url && o.url.startsWith("http") && !o.url.includes("web.whatsapp.com") ? `<a class="cb" target="_blank" rel="noopener" href="${esc(o.url)}">🔗 Ver anúncio</a>` : ""}
        ${SH ? (["arquivada", "alugada", "alugada_auto", "revisao"].includes(o.status) ? `<button class="cb" data-st="nova" data-id="${o.id}" title="Volta a aparecer para os clientes">↩ Voltar ao site</button>`
              : `<button class="cb" data-st="arquivada" data-id="${o.id}" title="Tira o anúncio do site (fica guardado)">🗄 Arquivar</button>`) : ""}
        <button class="cb bad" data-bad="${o.id}" title="Não é anúncio de aluguel — o robô aprende e barra parecidos">👎</button>
      </div>
    </div>
  </article>`;
}

$("#grid").onclick = async e => {
  const sb = e.target.closest("[data-st]");
  if (sb) { await api(`/home/opp/${sb.dataset.id}/status`, {method: "POST", body: {status: sb.dataset.st, clear_reports: sb.dataset.st === "nova"}});
    toast(sb.dataset.st === "arquivada" ? "Arquivado: saiu do site" : "Voltou ao site"); loadGrid(); return; }
  const m = e.target.dataset.more;
  if (m) { const t = $("#t" + m); t.classList.toggle("open"); e.target.textContent = t.classList.contains("open") ? "Mostrar menos ▴" : "Ver texto completo ▾"; }
  const b = e.target.dataset.bad;
  if (b) { await api(`/opportunities/${b}/feedback`, {method: "POST", body: {label: "ruim"}}); toast("Removido. O robô vai barrar parecidos."); showList(); }
};
let deb;
$("#fq").oninput = () => { clearTimeout(deb); deb = setTimeout(() => { F.q = $("#fq").value; F.page = 1; loadGrid(); }, 350); };
$("#fmin").onchange = () => { F.price_min = $("#fmin").value; F.page = 1; loadGrid(); };
$("#fmax").onchange = () => { F.price_max = $("#fmax").value; F.page = 1; loadGrid(); };
$("#ffresh").onchange = () => { F.freshness = $("#ffresh").value; F.page = 1; showList(); };
$("#ford").onchange = () => { F.order = $("#ford").value; F.page = 1; loadGrid(); };
if (SH) {
  $("#fref").oninput = () => { clearTimeout(deb); deb = setTimeout(() => { F.ref = $("#fref").value.replace(/\D/g, ""); F.page = 1; loadGrid(); }, 350); };
  $("#flista").onchange = () => { F.third_party = $("#flista").value; F.page = 1; loadGrid(); };
  $("#farch").onchange = () => { F.archived = $("#farch").checked ? "1" : ""; F.page = 1; loadGrid(); };
}
$("#fphone").onchange = () => { F.only_phone = $("#fphone").checked ? "1" : ""; F.page = 1; loadGrid(); };

/* ---------- fontes ---------- */
$("#goSources").onclick = showSources;
async function showSources() {
  $("#viewList").classList.add("hidden"); const v = $("#viewSources"); v.classList.remove("hidden");
  $$(".sec").forEach(a => a.classList.remove("on"));
  const [srcs, groups] = await Promise.all([api("/sources"), api("/fb_groups")]);
  const hs = srcs.filter(s => s.module === "home"), hg = groups.filter(g => g.module === "home");
  const wa = hs.find(s => (s.config || {}).platform === "whatsapp");
  const portals = hs.filter(s => Array.isArray((s.config || {}).urls));
  v.innerHTML = `
  <div class="result-head"><h1>Fontes do Home</h1><a class="muted" id="back">← voltar aos anúncios</a></div>
  <div class="panel"><h2>💬 WhatsApp (grupos) — ${wa && wa.active ? "<span style='color:var(--green)'>LIGADO</span>" : "<span class='muted'>DESLIGADO</span>"}</h2>
    <p class="muted">Para usar: deixe o WhatsApp Web (web.whatsapp.com) logado no número dedicado, no Chrome da extensão. Escreva o nome exato de cada grupo (um por linha) e ligue.</p>
    <textarea id="waGroups" placeholder="Alquiler Alicante&#10;Habitaciones Elche">${esc(((wa && wa.config.groups) || []).join("\n"))}</textarea>
    <div style="margin-top:10px;display:flex;gap:8px"><button class="ebtn" id="waSave">Salvar grupos</button>
      <button class="ebtn ${wa && wa.active ? "stop" : "go"}" id="waTog">${wa && wa.active ? "Desligar WhatsApp" : "Ligar WhatsApp"}</button></div></div>
  ${portals.map(s => `<div class="panel"><h2>🌐 Portais e sites ${s.config.builtin ? `(${esc(s.config.builtin.join(", "))} já incluídos para as 22 cidades + ${(s.config.urls || []).length} extras)` : `(${(s.config.urls || []).length} buscas)`}</h2><p class="muted">${esc(s.notes || "")}</p>
    <textarea data-urls="${s.id}" style="min-height:200px">${esc((s.config.urls || []).join("\n"))}</textarea>
    <div style="margin-top:10px"><button class="ebtn" data-saveurls="${s.id}">Salvar buscas</button></div></div>`).join("")}
  <div class="panel"><h2>👥 Grupos do Facebook (${hg.length})</h2>
    ${hg.map(g => `<div class="grow"><span><a href="${esc(g.url)}" target="_blank" rel="noopener">${esc(g.name)}</a> <span class="muted">· ${esc(g.region || "")}</span></span>
      <button class="ebtn ${g.active ? "go" : ""}" data-gtog="${g.id}" data-on="${g.active}">${g.active ? "Ligado" : "Desligado"}</button></div>`).join("")}
    <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap"><input id="gUrl" placeholder="Link do grupo do Facebook" style="flex:2"><input id="gName" placeholder="Nome do grupo" style="flex:1">
      <select id="gReg">${(SUMMARY && SUMMARY.city_list ? SUMMARY.city_list.map(c => c.name) : ["Alicante", "Elche", "Torrevieja"]).map(c => `<option>${esc(c)}</option>`).join("")}</select><button class="ebtn go" id="gAdd">Adicionar grupo</button></div></div>`;
  $("#back").onclick = showList;
  $("#waSave").onclick = async () => { await api("/sources/" + wa.id, {method: "PATCH", body: {config: {...wa.config, groups: $("#waGroups").value.split("\n").map(x => x.trim()).filter(Boolean)}}}); toast("Grupos do WhatsApp salvos"); };
  $("#waTog").onclick = async () => { await api("/sources/" + wa.id, {method: "PATCH", body: {active: wa.active ? 0 : 1, status: wa.active ? "identificado" : "em_analise"}}); showSources(); };
  $$("[data-saveurls]").forEach(b => b.onclick = async () => { const s = portals.find(x => x.id == b.dataset.saveurls);
    await api("/sources/" + s.id, {method: "PATCH", body: {config: {...s.config, urls: $(`[data-urls="${s.id}"]`).value.split("\n").map(x => x.trim()).filter(Boolean)}}}); toast("Buscas salvas"); });
  $$("[data-gtog]").forEach(b => b.onclick = async () => { await api("/fb_groups/" + b.dataset.gtog, {method: "PATCH", body: {active: b.dataset.on == "1" ? 0 : 1}}); showSources(); });
  $("#gAdd").onclick = async () => { const url = $("#gUrl").value.trim(); if (!url) return;
    await api("/fb_groups", {method: "POST", body: {name: $("#gName").value || url, url, region: $("#gReg").value, membership: "terceiro", active: 1, module: "home"}}); toast("Grupo adicionado"); showSources(); };
}

engine(); showList(); setInterval(engine, 15000);
