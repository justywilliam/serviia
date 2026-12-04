#!/usr/bin/env bash
# Instalação do SERVIIA num VPS Ubuntu (Contabo etc.). Rodar como root dentro da pasta do projeto:
#   bash install.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8000}"

echo "==> Pacotes do sistema"
apt-get update -y
DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv python3-pip postgresql postgresql-contrib

echo "==> PostgreSQL"
DB_PASS="$(openssl rand -hex 16)"
sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='serviia'" | grep -q 1 \
  && sudo -u postgres psql -c "ALTER USER serviia WITH PASSWORD '${DB_PASS}';" \
  || sudo -u postgres psql -c "CREATE USER serviia WITH PASSWORD '${DB_PASS}';"
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='serviia'" | grep -q 1 \
  || sudo -u postgres psql -c "CREATE DATABASE serviia OWNER serviia;"

echo "==> Python"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

if [ ! -f "$APP_DIR/.env" ]; then
  cat > "$APP_DIR/.env" <<EOF
DATABASE_URL=postgresql://serviia:${DB_PASS}@localhost:5432/serviia
SECRET_KEY=$(openssl rand -hex 32)
HOST=0.0.0.0
PORT=${PORT}
TIMEZONE=Europe/Madrid
ENGINE_AUTOSTART=1
EOF
  echo "Primeiro acesso: abra o painel e crie o usuário administrador"
else
  sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql://serviia:${DB_PASS}@localhost:5432/serviia|" "$APP_DIR/.env"
fi

echo "==> Serviço systemd"
cat > /etc/systemd/system/serviia.service <<EOF
[Unit]
Description=SERVIIA
After=network.target postgresql.service

[Service]
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/venv/bin/python -m app.main
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now serviia
command -v ufw >/dev/null && ufw allow "${PORT}/tcp" || true
sleep 3
systemctl --no-pager status serviia | head -5
echo "==> Pronto. Painel: http://$(curl -s ifconfig.me || echo IP-DO-SERVIDOR):${PORT}"
