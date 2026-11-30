#!/usr/bin/env bash
# Downloads Barlow Condensed SemiBold (the split-flap letters). Inter is already included.
# Both fonts are free under the SIL Open Font License.
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f BarlowCondensed-SemiBold.ttf ]; then
  curl -fsSL -o BarlowCondensed-SemiBold.ttf \
    https://github.com/google/fonts/raw/main/ofl/barlowcondensed/BarlowCondensed-SemiBold.ttf
  curl -fsSL -o Barlow-LICENSE.txt \
    https://github.com/google/fonts/raw/main/ofl/barlowcondensed/OFL.txt || true
fi
echo "Fonts ready."
