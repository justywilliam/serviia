/* SERVIA Home — painel do cliente (espanhol por padrão; bandeiras traduzem a interface).
   Os anúncios ficam sempre no idioma original. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

const T = {
  es: {
    salir: "Salir", lema: "Alquileres sin la burocracia de las inmobiliarias",
    lema2: "Sin comisiones abusivas. Aquí negocias directamente con el propietario.",
    perk1: "Solo anuncios de particulares, sin agencias", perk2: "Teléfono del propietario en cada anuncio",
    perk3: "Habitaciones, estudios y pisos, actualizados cada día", perk4: "22 ciudades de España",
    entrar: "Entrar", crear: "Crear cuenta", email: "Correo electrónico", pass: "Contraseña", pass2: "Repite la contraseña",
    nombre: "Nombre completo", tel: "Teléfono",
    r_min8: "Mínimo 8 caracteres", r_mayus: "Una letra mayúscula", r_minus: "Una letra minúscula", r_numero: "Un número", r_simbolo: "Un símbolo (!@#$…)",
    pend_t: "Tu cuenta está en revisión",
    pend_p: "Hemos recibido tu registro. En cuanto confirmemos el pago, activaremos tu acceso y podrás ver todos los anuncios.",
    pend_b: "Comprobar de nuevo", ciudad: "Ciudad", pmax: "Precio máx. (€/mes)", orden: "Ordenar", o_rec: "Más recientes",
    o_pasc: "Precio: menor a mayor", o_pdesc: "Precio: mayor a menor", buscar: "Buscar", buscar_ph: "amueblado, terraza, gastos incluidos…",
    foot: "Los anuncios se muestran en su idioma original.",
    todas: "Todas las ciudades", principales: "Ciudades principales", otras: "Otras ciudades",
    t_todos: "Todos", t_habitacion: "Habitación", t_estudio: "Estudio", t_1: "1 dormitorio", t_2: "2 dormitorios", t_3: "3 dormitorios", t_4: "4+ dormitorios", t_piso: "Piso / casa",
    b_habitacion: "Habitación", b_estudio: "Estudio", b_piso: "Piso", b_dorm: "dorm.", temporada: "Temporada",
    mes: "al mes", sin_precio: "Precio a consultar", ver_mas: "Ver más ▾", ver_menos: "Ver menos ▴",
    llamar: "Llamar", whatsapp: "WhatsApp", propietario: "Propietario", particular: "Particular",
    anuncios: n => `${n} anuncio${n === 1 ? "" : "s"}`, todos_anuncios: "Todos los anuncios",
    vacio: "No hay anuncios con estos filtros todavía. Prueba otra ciudad o vuelve más tarde: buscamos nuevos anuncios varias veces al día.",
    anterior: "‹ Anterior", siguiente: "Siguiente ›", pagina: (a, b) => `Página ${a} de ${b}`,
    hace_min: n => `hace ${n} min`, hace_h: n => `hace ${n} h`, ayer: "ayer", hace_d: n => `hace ${n} días`, sin_fecha: "fecha no indicada",
    e_credenciales: "Correo o contraseña incorrectos.", e_bloqueado: "Tu cuenta está bloqueada. Contáctanos.",
    e_email_existe: "Ya existe una cuenta con este correo. Entra con tu contraseña.", e_demasiados: "Demasiados intentos. Espera unos minutos.",
    e_nombre: "Escribe tu nombre y apellidos.", e_email: "Correo no válido.", e_tel: "Teléfono no válido.",
    e_pass: "La contraseña no cumple los requisitos.", e_pass2: "Las contraseñas no coinciden.", e_gen: "Algo ha fallado. Inténtalo de nuevo.",
    aun_pendiente: "Tu cuenta sigue en revisión.",
    soporte: "Hablar con soporte", hasta: d => `Acceso hasta ${d}`,
    venc_t: "Tu acceso ha caducado",
    venc_p: "Comprueba que tu mensualidad está al día. Si crees que es un error, contacta con nuestro soporte y lo resolvemos.",
    rech_t: "No hemos podido activar tu cuenta", rech_p: "Si crees que es un error, contacta con nuestro soporte.",
    e_rechazado: "Tu registro no fue aprobado. Contacta con soporte.",
  },
  pt: {
    salir: "Sair", lema: "Aluguéis sem a burocracia das imobiliárias",
    lema2: "Sem comissões abusivas. Aqui você negocia direto com o proprietário.",
    perk1: "Só anúncios de particulares, sem imobiliárias", perk2: "Telefone do proprietário em cada anúncio",
    perk3: "Quartos, estúdios e apartamentos, atualizados todo dia", perk4: "22 cidades da Espanha",
    entrar: "Entrar", crear: "Criar conta", email: "E-mail", pass: "Senha", pass2: "Repita a senha",
    nombre: "Nome completo", tel: "Telefone",
    r_min8: "Mínimo 8 caracteres", r_mayus: "Uma letra maiúscula", r_minus: "Uma letra minúscula", r_numero: "Um número", r_simbolo: "Um símbolo (!@#$…)",
    pend_t: "Sua conta está em análise",
    pend_p: "Recebemos seu cadastro. Assim que confirmarmos o pagamento, liberamos seu acesso e você verá todos os anúncios.",
    pend_b: "Verificar de novo", ciudad: "Cidade", pmax: "Preço máx. (€/mês)", orden: "Ordenar", o_rec: "Mais recentes",
    o_pasc: "Preço: menor para maior", o_pdesc: "Preço: maior para menor", buscar: "Buscar", buscar_ph: "mobiliado, terraço, contas incluídas…",
    foot: "Os anúncios aparecem no idioma original.",
    todas: "Todas as cidades", principales: "Cidades principais", otras: "Outras cidades",
    t_todos: "Todos", t_habitacion: "Quarto", t_estudio: "Estúdio", t_1: "1 quarto", t_2: "2 quartos", t_3: "3 quartos", t_4: "4+ quartos", t_piso: "Apto / casa",
    b_habitacion: "Quarto", b_estudio: "Estúdio", b_piso: "Apartamento", b_dorm: "quartos", temporada: "Temporada",
    mes: "por mês", sin_precio: "Preço a consultar", ver_mas: "Ver mais ▾", ver_menos: "Ver menos ▴",
    llamar: "Ligar", whatsapp: "WhatsApp", propietario: "Proprietário", particular: "Particular",
    anuncios: n => `${n} anúncio${n === 1 ? "" : "s"}`, todos_anuncios: "Todos os anúncios",
    vacio: "Ainda não há anúncios com esses filtros. Tente outra cidade ou volte mais tarde: buscamos anúncios novos várias vezes por dia.",
    anterior: "‹ Anterior", siguiente: "Próxima ›", pagina: (a, b) => `Página ${a} de ${b}`,
    hace_min: n => `há ${n} min`, hace_h: n => `há ${n} h`, ayer: "ontem", hace_d: n => `há ${n} dias`, sin_fecha: "data não informada",
    e_credenciales: "E-mail ou senha incorretos.", e_bloqueado: "Sua conta está bloqueada. Fale conosco.",
    e_email_existe: "Já existe uma conta com este e-mail. Entre com sua senha.", e_demasiados: "Muitas tentativas. Espere alguns minutos.",
    e_nombre: "Escreva seu nome e sobrenome.", e_email: "E-mail inválido.", e_tel: "Telefone inválido.",
    e_pass: "A senha não cumpre os requisitos.", e_pass2: "As senhas não são iguais.", e_gen: "Algo deu errado. Tente de novo.",
    aun_pendiente: "Sua conta ainda está em análise.",
    soporte: "Falar com o suporte", hasta: d => `Acesso até ${d}`,
    venc_t: "Seu acesso expirou",
    venc_p: "Confira se a sua mensalidade está em dia. Se isso for um engano, fale com o nosso suporte que resolvemos.",
    rech_t: "Não conseguimos ativar sua conta", rech_p: "Se isso for um engano, fale com o nosso suporte.",
    e_rechazado: "Seu cadastro não foi aprovado. Fale com o suporte.",
  },
  en: {
    salir: "Log out", lema: "Rentals without the real-estate agency hassle",
    lema2: "No outrageous fees. Here you deal directly with the owner.",
    perk1: "Private landlords only, no agencies", perk2: "Owner's phone number on every listing",
    perk3: "Rooms, studios and flats, updated every day", perk4: "22 cities across Spain",
    entrar: "Log in", crear: "Sign up", email: "Email", pass: "Password", pass2: "Repeat password",
    nombre: "Full name", tel: "Phone",
    r_min8: "At least 8 characters", r_mayus: "One uppercase letter", r_minus: "One lowercase letter", r_numero: "One number", r_simbolo: "One symbol (!@#$…)",
    pend_t: "Your account is under review",
    pend_p: "We've received your sign-up. As soon as we confirm your payment, we'll activate your access and you'll see every listing.",
    pend_b: "Check again", ciudad: "City", pmax: "Max price (€/month)", orden: "Sort by", o_rec: "Newest",
    o_pasc: "Price: low to high", o_pdesc: "Price: high to low", buscar: "Search", buscar_ph: "furnished, terrace, bills included…",
    foot: "Listings are shown in their original language.",
    todas: "All cities", principales: "Main cities", otras: "Other cities",
    t_todos: "All", t_habitacion: "Room", t_estudio: "Studio", t_1: "1 bedroom", t_2: "2 bedrooms", t_3: "3 bedrooms", t_4: "4+ bedrooms", t_piso: "Flat / house",
    b_habitacion: "Room", b_estudio: "Studio", b_piso: "Flat", b_dorm: "bed", temporada: "Short-term",
    mes: "per month", sin_precio: "Price on request", ver_mas: "Show more ▾", ver_menos: "Show less ▴",
    llamar: "Call", whatsapp: "WhatsApp", propietario: "Owner", particular: "Private landlord",
    anuncios: n => `${n} listing${n === 1 ? "" : "s"}`, todos_anuncios: "All listings",
    vacio: "No listings match these filters yet. Try another city or come back later: we look for new listings several times a day.",
    anterior: "‹ Previous", siguiente: "Next ›", pagina: (a, b) => `Page ${a} of ${b}`,
    hace_min: n => `${n} min ago`, hace_h: n => `${n} h ago`, ayer: "yesterday", hace_d: n => `${n} days ago`, sin_fecha: "date not given",
    e_credenciales: "Wrong email or password.", e_bloqueado: "Your account is blocked. Please contact us.",
    e_email_existe: "An account with this email already exists. Log in with your password.", e_demasiados: "Too many attempts. Please wait a few minutes.",
    e_nombre: "Enter your first and last name.", e_email: "Invalid email.", e_tel: "Invalid phone number.",
    e_pass: "The password doesn't meet the requirements.", e_pass2: "Passwords don't match.", e_gen: "Something went wrong. Please try again.",
    aun_pendiente: "Your account is still under review.",
    soporte: "Contact support", hasta: d => `Access until ${d}`,
    venc_t: "Your access has expired",
    venc_p: "Please check that your monthly payment is up to date. If you think this is a mistake, contact our support team.",
    rech_t: "We couldn't activate your account", rech_p: "If you think this is a mistake, contact our support team.",
    e_rechazado: "Your sign-up was not approved. Please contact support.",
  },
};
let LANG = (() => { try { return localStorage.getItem("sh_lang") || "es"; } catch { return "es"; } })();
if (!T[LANG]) LANG = "es";
const t = (k, ...a) => { const v = T[LANG][k] ?? T.es[k] ?? k; return typeof v === "function" ? v(...a) : v; };

const TYPES = [["", "t_todos"], ["habitacion", "t_habitacion"], ["estudio", "t_estudio"], ["1", "t_1"], ["2", "t_2"], ["3", "t_3"], ["4", "t_4"], ["piso", "t_piso"]];
const BADGE = {"home-quarto": "b_habitacion", "home-estudio": "b_estudio"};
let F = {ciudad: "", tipo: "", precio_max: "", orden: "", q: "", page: 1};
let CITIES = [], LAST = null, ME = null;

function toast(m) { const e = $("#toast"); e.textContent = m; e.classList.remove("hidden"); clearTimeout(e._h); e._h = setTimeout(() => e.classList.add("hidden"), 3200); }
async function api(path, opt = {}) {
  const r = await fetch("/api/c" + path, {method: opt.method || "GET", credentials: "same-origin",
    headers: {"Content-Type": "application/json"}, body: opt.body ? JSON.stringify(opt.body) : undefined});
  const d = await r.json().catch(() => ({}));
  return {ok: r.ok, status: r.status, d};
}

/* ---------------- idioma ---------------- */
function applyLang() {
  document.documentElement.lang = LANG;
  $$("[data-i18n]").forEach(e => { e.textContent = t(e.dataset.i18n); });
  $$("[data-i18n-ph]").forEach(e => { e.placeholder = t(e.dataset.i18nPh); });
  $$(".flag").forEach(b => b.classList.toggle("on", b.dataset.lang === LANG));
  if (CITIES.length) renderFilters();
  if (LAST) renderList(LAST);
  if (ME && ME.status !== "aprobado") renderState();
}
$$(".flag").forEach(b => b.onclick = () => { LANG = b.dataset.lang; try { localStorage.setItem("sh_lang", LANG); } catch {} applyLang(); });

/* ---------------- telas ---------------- */
function show(v) {
  ["vAuth", "vPending", "vApp"].forEach(id => $("#" + id).classList.toggle("hidden", id !== v));
  $("#meBox").classList.toggle("hidden", v === "vAuth");
}
async function boot() {
  applyLang();
  const r = await api("/me");
  if (!r.ok) return show("vAuth");
  ME = r.d;
  $("#meName").textContent = ME.name.split(" ")[0];
  $("#meUntil").textContent = ME.status === "aprobado" && ME.expires_at ? t("hasta", new Date(ME.expires_at).toLocaleDateString(LANG === "en" ? "en-GB" : LANG === "pt" ? "pt-BR" : "es-ES", {timeZone: "Europe/Madrid"})) : "";
  if (ME.status !== "aprobado") { renderState(); return show("vPending"); }
  show("vApp");
  if (!CITIES.length) CITIES = (await api("/ciudades")).d || [];
  renderFilters();
  load();
}

function renderState() {
  if (!ME) return;
  const st = ME.status;
  const [ic, tt, pp] = st === "vencido" ? ["🔒", "venc_t", "venc_p"] : st === "rechazado" ? ["✋", "rech_t", "rech_p"] : ["⏳", "pend_t", "pend_p"];
  $("#pendIc").textContent = ic; $("#pendT").textContent = t(tt); $("#pendP").textContent = t(pp);
  const msg = encodeURIComponent(`Hola, soy ${ME.name} (${ME.email}). Escribo desde la plataforma SERVIA Home.`);
  $("#pendWa").href = `https://wa.me/${ME.support || "34622818963"}?text=${msg}`;
  $("#pendWa").classList.toggle("hidden", st === "pendiente");
}

/* ---------------- entrar / criar conta ---------------- */
$$(".tab").forEach(b => b.onclick = () => {
  $$(".tab").forEach(x => x.classList.toggle("on", x === b));
  $("#fLogin").classList.toggle("hidden", b.dataset.tab !== "login");
  $("#fReg").classList.toggle("hidden", b.dataset.tab !== "reg");
});
const ERR = {credenciales: "e_credenciales", bloqueado: "e_bloqueado", rechazado: "e_rechazado", email_existe: "e_email_existe", demasiados_intentos: "e_demasiados"};
$("#fLogin").onsubmit = async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const r = await api("/login", {method: "POST", body: {email: f.get("email"), password: f.get("password")}});
  $("#loginErr").textContent = r.ok ? "" : t(ERR[r.d.error] || "e_gen");
  if (r.ok) boot();
};
function pwProblems(pw) {
  const p = [];
  if (pw.length < 8) p.push("min8");
  if (!/[A-Z]/.test(pw)) p.push("mayus");
  if (!/[a-z]/.test(pw)) p.push("minus");
  if (!/\d/.test(pw)) p.push("numero");
  if (!/[^A-Za-z0-9]/.test(pw)) p.push("simbolo");
  return p;
}
$("#fReg [name=password]").oninput = e => { const p = pwProblems(e.target.value); $$("#rules li").forEach(li => li.classList.toggle("ok", !p.includes(li.dataset.r))); };
$("#fReg").onsubmit = async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const err = $("#regErr");
  if ((f.get("nombre") || "").trim().split(/\s+/).length < 2) return err.textContent = t("e_nombre");
  if (pwProblems(f.get("password")).length) return err.textContent = t("e_pass");
  if (f.get("password") !== f.get("password2")) return err.textContent = t("e_pass2");
  const r = await api("/register", {method: "POST", body: {nombre: f.get("nombre"), telefono: f.get("telefono"), email: f.get("email"), password: f.get("password")}});
  if (!r.ok) {
    const fl = r.d.fields || {};
    err.textContent = t(ERR[r.d.error] || (fl.nombre ? "e_nombre" : fl.email ? "e_email" : fl.telefono ? "e_tel" : fl.password ? "e_pass" : "e_gen"));
    return;
  }
  err.textContent = "";
  boot();
};
$("#pendCheck").onclick = async () => { await boot(); if (ME && ME.status !== "aprobado") toast(t("aun_pendiente")); };
$("#logout").onclick = async () => { await api("/logout", {method: "POST"}); ME = null; LAST = null; show("vAuth"); };

/* ---------------- filtros ---------------- */
function renderFilters() {
  const main = CITIES.filter(c => c.principal), other = CITIES.filter(c => !c.principal);
  const opt = c => `<option value="${esc(c.name)}" ${F.ciudad === c.name ? "selected" : ""}>${esc(c.label)}</option>`;
  $("#fCity").innerHTML = `<option value="">${esc(t("todas"))}</option>
    <optgroup label="${esc(t("principales"))}">${main.map(opt).join("")}</optgroup>
    <optgroup label="${esc(t("otras"))}">${other.map(opt).join("")}</optgroup>`;
  $("#fTypes").innerHTML = TYPES.map(([v, k]) => `<button class="chip ${F.tipo === v ? "on" : ""}" data-t="${v}">${esc(t(k))}</button>`).join("");
}
$("#fCity").onchange = e => { F.ciudad = e.target.value; F.page = 1; load(); };
$("#fTypes").onclick = e => { const b = e.target.closest("[data-t]"); if (!b) return; F.tipo = b.dataset.t; F.page = 1; renderFilters(); load(); };
$("#fOrder").onchange = e => { F.orden = e.target.value; F.page = 1; load(); };
let deb;
$("#fPrice").oninput = e => { clearTimeout(deb); deb = setTimeout(() => { F.precio_max = e.target.value; F.page = 1; load(); }, 450); };
$("#fQ").oninput = e => { clearTimeout(deb); deb = setTimeout(() => { F.q = e.target.value.trim(); F.page = 1; load(); }, 450); };

/* ---------------- anúncios ---------------- */
async function load() {
  const q = new URLSearchParams(Object.entries(F).filter(([, v]) => v !== "" && v != null));
  const r = await api("/anuncios?" + q);
  if (r.status === 401) return show("vAuth");
  if (r.status === 403) return boot();
  LAST = r.d;
  renderList(r.d);
}
function ago(iso) {
  if (!iso) return t("sin_fecha");
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return t("hace_min", Math.max(1, m));
  if (m < 1440) return t("hace_h", Math.round(m / 60));
  const d = Math.round(m / 1440);
  return d === 1 ? t("ayer") : t("hace_d", d);
}
function badge(o) {
  if (BADGE[o.category_slug]) return t(BADGE[o.category_slug]);
  const n = (o.category_slug || "").match(/home-(\d)/);
  return n ? `${t("b_piso")} · ${n[1]}${n[1] === "4" ? "+" : ""} ${t("b_dorm")}` : t("b_piso");
}
const prettyTel = p => { const d = (p || "").replace(/[^\d+]/g, ""); const m = d.match(/^\+34(\d{3})(\d{3})(\d{3})$/); return m ? `${m[1]} ${m[2]} ${m[3]}` : d; };
function card(o) {
  const tel = (o.phone || "").replace(/[^\d+]/g, "");
  const name = o.author_name || t("propietario");
  const long = (o.text || "").length > 300;
  return `<article class="ad">
    <div class="ad-top">
      <div>
        <span class="badge">${esc(badge(o))}</span>${o.rental_term === "temporada" ? `<span class="badge temp">${esc(t("temporada"))}</span>` : ""}
        <div class="where">📍 ${esc(o.ciudad || "")}</div>
        <div class="when">${esc(ago(o.published_at || o.discovered_at))}</div>
      </div>
      <div class="price">${o.price ? `<div class="v">${o.price.toLocaleString("es-ES")} €</div><div class="u">${esc(t("mes"))}</div>` : `<div class="none">${esc(t("sin_precio"))}</div>`}</div>
    </div>
    <div class="txt ${long ? "long" : ""}" lang="es">${esc(o.text)}</div>
    ${long ? `<button class="link more" data-more>${esc(t("ver_mas"))}</button>` : ""}
    <div class="contact">
      <div class="who"><div class="av">${esc(name.trim()[0] || "?").toUpperCase()}</div>
        <div><div class="nm">${esc(name)}</div><div class="ty">${esc(t("particular"))}</div></div></div>
      <div class="cbtns">
        <a class="cb call" href="tel:${esc(tel)}">📞 ${esc(prettyTel(o.phone))}</a>
        <a class="cb wa" target="_blank" rel="noopener" href="https://wa.me/${esc(tel.replace("+", ""))}">${esc(t("whatsapp"))}</a>
      </div>
    </div>
  </article>`;
}
function renderList(d) {
  const c = CITIES.find(x => x.name === F.ciudad);
  $("#resTitle").textContent = c ? c.label : t("todos_anuncios");
  $("#resCount").textContent = t("anuncios", d.total);
  $("#grid").innerHTML = d.items.map(card).join("") || `<div class="empty">🏠<br><br>${esc(t("vacio"))}</div>`;
  const pages = Math.max(1, Math.ceil(d.total / d.size));
  $("#pager").innerHTML = pages > 1 ? `<button class="btn" id="pp" ${F.page <= 1 ? "disabled" : ""}>${esc(t("anterior"))}</button>
    <span class="muted">${esc(t("pagina", F.page, pages))}</span><button class="btn" id="pn" ${F.page >= pages ? "disabled" : ""}>${esc(t("siguiente"))}</button>` : "";
  if ($("#pp")) { $("#pp").onclick = () => { F.page--; load(); scrollTo(0, 0); }; $("#pn").onclick = () => { F.page++; load(); scrollTo(0, 0); }; }
}
$("#grid").onclick = e => {
  const b = e.target.closest("[data-more]"); if (!b) return;
  const tx = b.previousElementSibling; const open = tx.classList.toggle("open");
  b.textContent = t(open ? "ver_menos" : "ver_mas");
};

boot();
