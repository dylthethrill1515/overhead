#!/usr/bin/env bash
# Downloads Barlow Condensed SemiBold and Bold (the split-flap letters). Inter is already included.
# Both fonts are free under the SIL Open Font License.
set -euo pipefail
cd "$(dirname "$0")"
BASE=https://github.com/google/fonts/raw/main/ofl/barlowcondensed
for f in BarlowCondensed-SemiBold.ttf BarlowCondensed-Bold.ttf; do
  if [ ! -f "$f" ]; then
    # a failed download is skipped; the board falls back to SemiBold
    curl -fsSL -o "$f.part" "$BASE/$f" && mv "$f.part" "$f" || { rm -f "$f.part"; echo "Could not download $f"; }
  fi
done
[ -f Barlow-LICENSE.txt ] || curl -fsSL -o Barlow-LICENSE.txt "$BASE/OFL.txt" || true
echo "Fonts ready."
