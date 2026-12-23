#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: import_glb.sh <source.glb> <dest-relative-path> [--max-tex 512|1024]"
  echo "Example: import_glb.sh ~/storage/downloads/car.glb public/models/car.glb --max-tex 512"
  exit 1
fi

SRC="$1"
DEST="$2"
MAX_TEX=""

if [[ $# -ge 3 ]]; then
  if [[ "$3" == "--max-tex" && $# -ge 4 ]]; then
    MAX_TEX="$4"
  else
    echo "Error: unrecognised flag '$3' (expected: --max-tex <size>)"
    exit 1
  fi
fi

if [[ ! -f "$SRC" ]]; then
  echo "Error: source file not found: $SRC"
  exit 1
fi

if [[ -n "$MAX_TEX" ]] && ! [[ "$MAX_TEX" =~ ^[0-9]+$ ]]; then
  echo "Error: --max-tex must be a positive integer (e.g. 512 or 1024), got '$MAX_TEX'"
  exit 1
fi

mkdir -p "$(dirname "$DEST")"

if [[ -n "$MAX_TEX" ]]; then
  echo "Optimising textures to ${MAX_TEX}x${MAX_TEX} -> $DEST ..."
  mkdir -p logs
  npx --yes @gltf-transform/cli resize "$SRC" "$DEST" --width "$MAX_TEX" --height "$MAX_TEX" > logs/import_glb.log 2>&1 || {
    echo "Optimisation failed; tail of logs/import_glb.log:"
    tail -n 20 logs/import_glb.log
    exit 1
  }
else
  cp "$SRC" "$DEST"
fi

SIZE_KB=$(du -k "$DEST" | cut -f1)
echo "Installed $DEST (${SIZE_KB} KB)."

# Mobile GPU budget nudges: >1.5 MB for props/vehicles, >4 MB for hero characters.
if [[ -n "$MAX_TEX" && "$MAX_TEX" -le 512 ]]; then
  if (( SIZE_KB > 1500 )); then
    echo "Warning: ${DEST} is ${SIZE_KB} KB (> 1500 KB prop budget). Consider decimating geometry or lowering textures."
  fi
elif (( SIZE_KB > 4000 )); then
  echo "Warning: ${DEST} is ${SIZE_KB} KB (> 4000 KB hero character budget). Consider decimating geometry or lowering textures."
elif (( SIZE_KB > 1500 )); then
  echo "Note: ${DEST} is ${SIZE_KB} KB. Fine for a hero character (<= 4000 KB), heavy for repeated props (<= 1500 KB)."
fi
