#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$(readlink -f -- "$0")")/.." && pwd)
BIN="$HOME/.local/bin"
DEST="$BIN/bestmove"
mkdir -p "$BIN"
if [[ -e "$DEST" || -L "$DEST" ]]; then
    [[ -L "$DEST" && $(readlink -f -- "$DEST") == "$ROOT/scripts/bestmove" ]] || {
        echo "Refusing to overwrite existing $DEST" >&2; exit 1;
    }
else
    ln -s "$ROOT/scripts/bestmove" "$DEST"
fi
echo "Installed: $DEST"
if ! command -v bestmove >/dev/null 2>&1; then
    echo 'Add ~/.local/bin to PATH (Fish: fish_add_path ~/.local/bin; Bash/Zsh: export PATH="$HOME/.local/bin:$PATH").'
fi
"$DEST" --help
