#!/bin/sh
# Render both layouts of the GitHub Pages demo.

set -eu

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
  printf 'Usage: %s OUT_DIR\n' "$0" >&2
  exit 2
fi
OUT=$1

STACKED=5578628ca
COPY_PATH=ddb27c518
FILE_ICON=32e7d8b89
LINE_NUMBERS=55bb6d681

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$HERE/../.." && pwd)
render() {
  dest=$1
  shift
  "$ROOT/pr-tour" render --no-open --repo "$ROOT" "$@" \
    --range "${STACKED}^..${STACKED}" --walkthrough "$HERE/01-stacked-diffs.md" \
    --range "${COPY_PATH}^..${COPY_PATH}" --walkthrough "$HERE/02-copy-path.md" \
    --range "${FILE_ICON}^..${FILE_ICON}" --walkthrough "$HERE/03-file-icon.md" \
    --range "${LINE_NUMBERS}^..${LINE_NUMBERS}" --walkthrough "$HERE/04-line-align.md" \
    --out="$dest"
}

render "$OUT/index.html"
render "$OUT/side-by-side.html" --side-by-side
python3 "$HERE/polish_demo.py" -- "$OUT/index.html"
python3 "$HERE/polish_demo.py" --side-by-side -- "$OUT/side-by-side.html"
echo "Demo HTML written to $OUT"
