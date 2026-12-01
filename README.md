# best-move. — Daily Chess Column (v0.3)

Five shared, untimed daily positions; one decision per position. Compare your move against canonical Stockfish rankings and the actual community distribution. Solo practice and unlimited practice use a disjoint position pool and support an optional 25-second clock. Guests can play; accounts retain history and appear on the daily leaderboard.

## Start

    docker compose build
    docker compose run --rm bestmove python -m bestmove.prepare --limit 32 --depth 14
    docker compose up -d

Open http://localhost:8000. If the optional browser engine download fails during build, run with INSTALL_BROWSER_ENGINE=0. The daily game uses precomputed scores and does not require WASM; browser Stockfish is a post-submission analysis option. Preparing positions once offline avoids per-player engine cost.

## Board & pieces

Open the Board & pieces panel. Five actual, human-drawn SVG sets (Classic/Cburnett, Merida, Chessnut, Fantasy, Spatial), seven CSS board palettes, three sizes. Large is default: painted artwork targets 92% of the square's longest dimension, pawns 78%; Extra large targets 97% and 87%. Images are fit by measured opaque bounds rather than stretching or clipping their SVGs. Settings persist in localStorage on this device. No account required. All 60 pieces are stored in static/pieces. See static/pieces/CREDITS.txt and THIRD_PARTY.md.

## Position preparation

Stockfish is used offline to rank every legal move. The starter PGN contains four historical games; it is only a small smoke-test bank. For public use build thousands of positions from CC0 Lichess PGNs or puzzle CSV files.

    docker compose run --rm bestmove python -m bestmove.prepare --pgn data/starter.pgn --limit 32 --depth 14

Additional input flags: --pgn FILES, --puzzles FILES, --max-games, --max-puzzles, --verify, --engine. Mount external datasets into the container read-only or run the importer locally. The --verify flag repeats screening at two extra depths. Maintain identical engine settings for an existing database. The disjoint daily pool never repeats a published position; replenish it before it is exhausted.

Native setup: install Stockfish, create a Python virtual environment, install requirements-dev.txt, run python -m bestmove.prepare, then uvicorn bestmove.app:app --host 127.0.0.1 --port 8000. Set STOCKFISH_PATH if needed. Optional browser WASM: sh scripts/install-browser-engine.sh.

## Tests

    pip install -r requirements-dev.txt
    python -m pytest -q
    node --check static/app.js
    node --check static/appearance.js

## Data and deployment

The existing v0.2 SQLite database path and schema are unchanged. Preserve your runtime directory or Docker volume when upgrading. Never copy live SQLite files without a consistent backup. The compose file binds only to localhost. For public hosting, configure a TLS reverse proxy, BESTMOVE_SECURE_COOKIE=1, BESTMOVE_ORIGIN to the public origin, request limits and backups. Configure a consistent UTC edition reset. External engines and repeat guest identities cannot be fully prevented; leaderboards are honor-system rankings. No competitive prizes are recommended.

License: GPL-3.0; third-party artwork has its own terms. Before public redistribution of Stockfish binaries/WASM, provide the corresponding source and relevant license notices.
