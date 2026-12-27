#!/usr/bin/env bash
set -euo pipefail

REPO_RAW="https://raw.githubusercontent.com/PixelGlimmer/moonbot/main"
BOT_DIR="/home/moon/discord_bot"
VENV_DIR="$BOT_DIR/venv"
SERVICE_NAME="discord-bot"
BOT_USER="moon"

echo "==> 1. Создаю каталог $BOT_DIR"
mkdir -p "$BOT_DIR/logs"
chown -R "$BOT_USER":"$BOT_USER" "$BOT_DIR"

echo "==> 2. Скачиваю файлы с GitHub"
sudo -u "$BOT_USER" wget -q "$REPO_RAW/bot.py" -O "$BOT_DIR/bot.py"
sudo -u "$BOT_USER" wget -q "$REPO_RAW/first_setup.py" -O "$BOT_DIR/first_setup.py"

echo "==> 3. Создаю виртуальное окружение"
sudo -u "$BOT_USER" python3 -m venv "$VENV_DIR"
sudo -u "$BOT_USER" "$VENV_DIR/bin/pip" install --upgrade pip
sudo -u "$BOT_USER" "$VENV_DIR/bin/pip" install "discord.py==2.5.2" "aiohttp[socks]" python-dotenv

echo "==> 4. Запускаю первичную настройку (если config.json ещё нет)"
if [ ! -f "$BOT_DIR/config.json" ]; then
    sudo -u "$BOT_USER" "$VENV_DIR/bin/python" "$BOT_DIR/first_setup.py"
else
    echo "config.json уже существует — пропускаю мастер."
fi

echo "==> 5. Создаю systemd-службу $SERVICE_NAME"
cat > "/etc/systemd/system/${SERVICE_NAME}.service" << SERVICEEOF
[Unit]
Description=Discord Bot (Kage Information)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$BOT_USER
WorkingDirectory=$BOT_DIR
ExecStart=$VENV_DIR/bin/python $BOT_DIR/bot.py
Restart=always
RestartSec=10
StandardOutput=append:$BOT_DIR/logs/systemd.log
StandardError=append:$BOT_DIR/logs/systemd.log

[Install]
WantedBy=multi-user.target
SERVICEEOF

echo "==> 6. Перезагружаю systemd и запускаю службу"
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"
systemctl restart "$SERVICE_NAME"
sleep 4
systemctl status "$SERVICE_NAME" --no-pager || true

echo "==> Готово. Логи: journalctl -u $SERVICE_NAME -f"
