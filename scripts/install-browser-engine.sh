#!/bin/sh
# Pinned upstream release, no remote code execution.
set -eu
cd "$(dirname "$0")/.."
mkdir -p static/engine
base=https://github.com/nmrugg/stockfish.js/releases/download/v19.0.1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
for name in stockfish-19-lite-single.js stockfish-19-lite-single.wasm; do
  curl --fail --location --retry 2 --connect-timeout 15 --max-time 180 "$base/$name" -o "$work/$name"
done
[ "$(od -An -tx1 -N4 "$work/stockfish-19-lite-single.wasm" | tr -d ' \n')" = 0061736d ]
[ -s "$work/stockfish-19-lite-single.js" ]
cp "$work/"* static/engine/
printf '%s\n' 'Stockfish.js v19.0.1; GPL-3.0; https://github.com/nmrugg/stockfish.js/tree/v19.0.1' > static/engine/SOURCE.txt
