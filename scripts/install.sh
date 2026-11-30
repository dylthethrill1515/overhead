#!/usr/bin/env bash
# One-time setup on the Raspberry Pi. Run from the project folder:  ./scripts/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
chmod +x scripts/*.sh scripts/*.py fonts/*.sh 2>/dev/null || true
DIR="$(pwd)"
ME="$(whoami)"
say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

say "Installing system packages (a few minutes)"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-pygame python3-requests python3-evdev python3-pil git curl network-manager libgl1-mesa-dri libegl-mesa0 libgbm1

say "Getting fonts"
bash fonts/get-fonts.sh

say "Settings"
[ -f settings.toml ] || cp settings.example.toml settings.toml
mkdir -p "$HOME/.overhead"

say "Permissions for screen and remote"
sudo usermod -aG video,render,input "$ME"

say "Board service (starts at power-on, restarts if it stops)"
sudo tee /etc/systemd/system/overhead.service >/dev/null <<UNIT
[Unit]
Description=Overhead split-flap board
After=network-online.target
Wants=network-online.target

[Service]
User=$ME
WorkingDirectory=$DIR
Environment=SDL_VIDEODRIVER=kmsdrm
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 -m overhead
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

say "Wi-Fi setup helper (hotspot if no known Wi-Fi is found)"
sudo tee /etc/systemd/system/overhead-wifi.service >/dev/null <<UNIT
[Unit]
Description=Overhead Wi-Fi setup hotspot
After=NetworkManager.service

[Service]
Environment=OVERHEAD_STATE=$HOME/.overhead
Environment=OVERHEAD_USER=$ME
ExecStart=/usr/bin/python3 $DIR/scripts/wifi_setup.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT

say "Quieter screen and fewer memory-card writes"
CMD=/boot/firmware/cmdline.txt
[ -f "$CMD" ] || CMD=/boot/cmdline.txt
grep -q "consoleblank=0" "$CMD" || sudo sed -i '1 s/$/ consoleblank=0 vt.global_cursor_default=0 quiet/' "$CMD"
sudo mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=20M\n' | sudo tee /etc/systemd/journald.conf.d/overhead.conf >/dev/null

# The board owns the screen: no login prompt drawn over it (Ctrl+Alt+F2 still gives a login if ever needed)
sudo systemctl disable getty@tty1.service 2>/dev/null || true

# Native 1920x1200 in full colour
bash scripts/set-resolution.sh 1200 >/dev/null

sudo systemctl daemon-reload
sudo systemctl enable overhead.service overhead-wifi.service
say "Done. Restart with:  sudo reboot"
