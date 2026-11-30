#!/usr/bin/env bash
# Saves another Wi-Fi network (e.g. at a relative's home). The Pi joins it whenever it's in range.
# Usage:  ./scripts/add-wifi.sh "Network name" "password"
set -euo pipefail
if [ $# -ne 2 ]; then echo 'Usage: ./scripts/add-wifi.sh "Network name" "password"'; exit 1; fi
sudo nmcli connection add type wifi con-name "$1" ifname wlan0 ssid "$1" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$2" connection.autoconnect yes connection.autoconnect-priority 10
echo "Saved \"$1\". Saved networks:"
nmcli -f NAME,TYPE connection show | grep -i wifi || true
