#!/usr/bin/env bash
# Gets the latest version from GitHub and restarts the board.
set -euo pipefail
cd "$(dirname "$0")/.."
git pull --ff-only
bash fonts/get-fonts.sh
sudo systemctl restart overhead
echo "Updated and restarted."
