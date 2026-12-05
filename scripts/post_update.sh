#!/usr/bin/env bash
# Roda depois de cada "Atualizar sistema" (e na 1ª vez que o SERVIA Serviços sobe com esta versão).
# Cria o segundo robô, o SERVIA Home, como um serviço separado na porta 8001, com banco próprio.
# Os dois usam a mesma pasta de código: cada atualização vale para os dois.
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
UNIT=/etc/systemd/system/serviia-home.service
PY="$DIR/venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"
mkdir -p "$DIR/data"

if [ ! -f "$UNIT" ]; then
  cat > "$UNIT" <<UNITEOF
[Unit]
Description=SERVIA Home (robô de aluguéis)
After=network.target

[Service]
WorkingDirectory=$DIR
Environment=APP_MODE=home
Environment=PORT=8001
Environment=DATABASE_URL=sqlite:///$DIR/data/home.db
Environment=ENGINE_AUTOSTART=0
ExecStart=$PY -m app.main
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNITEOF
  systemctl daemon-reload
  systemctl enable serviia-home >/dev/null 2>&1
  command -v ufw >/dev/null && ufw allow 8001/tcp >/dev/null 2>&1 || true
  echo "serviço serviia-home criado"
fi

# reinicia os dois robôs daqui a 3 segundos (fora deste processo, para a resposta chegar ao painel)
if [ "${1:-}" = "restart" ]; then
  if command -v systemd-run >/dev/null; then
    systemd-run --on-active=3 --unit="serviia-restart-$(date +%s)" /bin/systemctl restart serviia serviia-home >/dev/null 2>&1 \
      && echo "reinício agendado" && exit 0
  fi
  echo "sem systemd-run"
  exit 3
fi
systemctl start serviia-home >/dev/null 2>&1 || true
exit 0
