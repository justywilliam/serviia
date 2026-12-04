/* Ponte painel → extensão: quando você clica em Iniciar / Buscar só aluguéis no painel SERVIIA,
   o robô começa NA HORA (sem esperar o ciclo de 1 minuto). Só age na página do servidor configurado. */
(async () => {
  try {
    const {server} = await chrome.storage.local.get("server");
    if (!server || new URL(server).origin !== location.origin) return;
    document.documentElement.setAttribute("data-serviia-ext", chrome.runtime.getManifest().version);
    window.addEventListener("message", e => {
      if (e.source !== window || !e.data || e.data.serviia !== "kick") return;
      chrome.runtime.sendMessage({type: "kick"}).catch(() => {});
    });
  } catch {}
})();
