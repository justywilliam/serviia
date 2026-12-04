const $ = s => document.querySelector(s);
const out = t => $("#out").textContent = t;
const send = msg => new Promise(r => chrome.runtime.sendMessage(msg, r));

async function load() {
  const s = await chrome.storage.local.get(["server", "key", "lastCycle", "lastResult", "running", "pending", "readerSource"]);
  let us = false; try { us = !!(chrome.userScripts && chrome.userScripts.execute); } catch {}
  $("#reader").innerHTML = us ? `✔ Leitor atualizado pelo servidor${s.readerSource ? " (" + s.readerSource + ")" : ""}`
    : `⚠ Ligue <b>"Permitir scripts do usuário"</b> nos detalhes da extensão para receber atualizações sem baixar`;
  $("#server").value = s.server || ""; $("#key").value = s.key || "";
  if (s.running) out("Ciclo em andamento…");
  else if (s.lastResult) { const r = s.lastResult;
    out(`Último ciclo: ${new Date(r.at).toLocaleString()}\nGrupos lidos: ${r.groups} · posts: ${r.fetched} · novas: ${r.new} · fundidas: ${r.merged}` +
        (r.errors.length ? `\nErros: ${r.errors.join("; ")}` : "")); }
  const pend = s.pending || [];
  $("#pend").innerHTML = pend.length ? "<b>Publicações preparadas (confira a aba e publique):</b>" + pend.map(p =>
    `<div><span>${p.group || "grupo"}</span><span><button data-ok="${p.id}">Publiquei</button><button data-no="${p.id}">Cancelar</button></span></div>`).join("") : "";
}
$("#save").onclick = async () => {
  await chrome.storage.local.set({server: $("#server").value.trim(), key: $("#key").value.trim()});
  const r = await send({type: "test"});
  out(r.ok ? `Conectado ✔\nRobô: ${r.c.engine_state} · fase: ${r.c.phase}\nGrupos cadastrados: ${r.c.groups.length}\nColeta automática: ${r.c.collect_active ? "ligada" : "desligada (inicie o robô no painel)"}` : "Erro: " + r.error);
  send({type: "reschedule"});
};
$("#cycle").onclick = async () => { out("Rodando ciclo… (as abas abrem em segundo plano)"); const r = await send({type: "cycle"}); load(); if (r && r.errors && r.errors.length) out("Erros: " + r.errors.join("; ")); };
$("#stop").onclick = async () => { await send({type: "stop"}); out("Parando… o que já foi lido está sendo enviado ao painel. Para voltar: Iniciar no painel."); };
$("#capture").onclick = async () => { out("Capturando…"); const r = await send({type: "captureTab"}); out(r.error ? "Erro: " + r.error : `Lidos ${r.fetched} · novas ${r.new || 0} · fundidas ${r.merged || 0} · descartadas ${r.discarded || 0}`); };
$("#pend").onclick = async e => {
  const id = Number(e.target.dataset.ok || e.target.dataset.no); if (!id) return;
  await send({type: "confirm", id, status: e.target.dataset.ok ? "executada" : "cancelada"}); load();
};
load();
