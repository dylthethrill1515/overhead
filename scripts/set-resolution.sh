#!/usr/bin/env bash
# Screen resolution: "1200" (1920x1200, default), "1080" (1920x1080 fallback, thin bars) or "auto".
# The "-32" asks for full 32-bit colour (the Pi otherwise uses 16-bit, which looks grainy).
set -euo pipefail
CMD=/boot/firmware/cmdline.txt
[ -f "$CMD" ] || CMD=/boot/cmdline.txt
sudo sed -i 's/ video=HDMI-A-1:[^ ]*//' "$CMD"
case "${1:-}" in
  1200) sudo sed -i '1 s/$/ video=HDMI-A-1:1920x1200MR-32@60/' "$CMD" ;;
  1080) sudo sed -i '1 s/$/ video=HDMI-A-1:1920x1080-32@60/' "$CMD" ;;
  auto) ;;
  *) echo "Usage: ./scripts/set-resolution.sh 1200|1080|auto"; exit 1 ;;
esac
echo "Set. Restart with: sudo reboot"
