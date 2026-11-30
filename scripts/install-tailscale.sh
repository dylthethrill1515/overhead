#!/usr/bin/env bash
# Remote access from your Mac, anywhere (free Tailscale account needed).
set -euo pipefail
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --ssh
echo
echo "Approve the link above on your Mac. Then, in the Tailscale admin page,"
echo "open this machine's menu and choose 'Disable key expiry'."
