# best-move. — Daily Chess Column (v0.8)

Five shared, timed daily positions; one decision per position. Compare your move against canonical Stockfish rankings and the actual community distribution. Solo practice and unlimited practice use a disjoint position pool and default to a 25-second clock; untimed practice is separate. Guests can play; accounts retain history and appear on the daily leaderboard.

## Start

    docker compose build
    docker compose run --rm bestmove python -m bestmove.sample_games
    docker compose run --rm bestmove python -m bestmove.prepare --everyday --pgn /app/runtime/everyday.pgn --limit 80 --depth 14
    docker compose up -d --wait --wait-timeout 60

Open http://localhost:8000. If the optional browser engine download fails during build, run with INSTALL_BROWSER_ENGINE=0. The daily game uses precomputed scores and does not require WASM; browser Stockfish is a post-submission analysis option. Preparing positions once offline avoids per-player engine cost.

## Board & pieces

Open Settings → Board & pieces. Five actual, human-drawn SVG sets (Classic/Cburnett, Merida, Chessnut, Fantasy, Spatial), seven CSS board palettes, three sizes. Large is default: painted artwork targets 92% of the square's longest dimension, pawns 78%; Extra large targets 97% and 87%. Images are fit by measured opaque bounds rather than stretching or clipping their SVGs. Settings persist in localStorage on this device. No account required. All 60 pieces are stored in static/pieces. See static/pieces/CREDITS.txt and THIRD_PARTY.md.

## Position preparation

Stockfish is used offline to rank every legal move. The starter PGN contains four historical games for smoke tests only; it is excluded from new everyday challenges. For public use build thousands of positions from CC0 Lichess PGNs or puzzle CSV files.

    docker compose run --rm bestmove python -m bestmove.sample_games --month 2025-11 --games 350
    docker compose run --rm bestmove python -m bestmove.prepare --everyday --pgn /app/runtime/everyday.pgn --limit 80 --depth 14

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

## Move explanations and language coach

After submitting a move, select **Explain this move**. The analysis replays each stored UCI continuation using python-chess and reports its legal checks, captures, promotions, material balance, and suggested opponent reply. Equal-scoring alternatives are not treated as mistakes. The language coach supports questions about the position, material, tactics, opponent replies, and evaluation. Without a model, it uses deterministic keyword intent routing and natural-language evidence selection. It never makes up chess facts. Neither mode runs a new Stockfish search.

Optional local Ollama model: configure BESTMOVE_NLP_URL (an Ollama base URL reachable from the container) and BESTMOVE_NLP_MODEL (an installed model) in .env, then recreate the service. Example BESTMOVE_NLP_URL=http://host.docker.internal:11434 and BESTMOVE_NLP_MODEL=qwen3:8b. The host must accept connections from the Docker bridge; Ollama bound to 127.0.0.1 is not reachable this way. Do not expose Ollama on the public Internet. A dedicated private Docker network or a firewall-restricted host listener is recommended. The model returns only validated evidence IDs; the server renders verified facts. Model failures or busy instances fall back to local language rules. Only completed rounds owned by the current session can be explained. Model requests are optional, bounded and cached in memory.

## Startup troubleshooting

    docker compose up -d --wait --wait-timeout 60
    curl -fsS http://127.0.0.1:8000/healthz
    xdg-open http://127.0.0.1:8000/

If health fails, run docker compose ps and docker compose logs --tail=100 bestmove. Do not delete the database volume or repeat preparation just to restart the site. The health check waits for the application and SQLite to be available.

## v0.5 gameplay changes
Default daily and practice clock: 25 seconds. Untimed practice does not expose daily positions. The new timed daily competition and ordinary-game position bank are separate from the legacy editions; existing accounts, previous rounds and historical positions are retained. Import ordinary rated games (1000–1800 Lichess rating) using the two commands above. The importer streams a prefix of the CC0 archive, stops after the requested games, and selects early/midgame positions with reasonably balanced evaluations. It does not download an entire monthly archive. The pool is not a representative statistical sample or a guarantee of human difficulty. Scores are still stored for ranking but displayed as verbal grades. During play on desktop and mobile only the review pane scrolls; the board remains visible. For additional banks use another month and the same engine settings.

## v0.6: The daily chess club

A themed lightweight title screen, prominent daily action, progress marks, UTC reset countdown, streak, direct untimed mode, optional sound and ambient motion, and a proper settings dialog. The board retains its square nodes and piece images during selection and previews. The existing everyday bank is unchanged: no new import is needed for this upgrade. Read [the design research and validation plan](docs/DESIGN_RESEARCH.md). Browser smoke tests check fixed geometry, piece DOM identity and settings across desktop, mobile portrait and landscape.

## v0.7 — Board-centered opening

The homepage now has a real square CSS board with licensed SVG pieces arranged around it. The first new position flies into place, followed by a continuous uniform zoom to the fixed gameplay board. The server reserves a bounded 1.6-second setup interval before the normal 25 seconds; the animation fits within that interval. Returning to an active round never changes its original deadline. Reduced-motion preferences or disabling intro motion skip the animation. No change to the position database, account schema, or gameplay piece sizes. On subsequent rounds the existing direct transition is retained. Network latency can reduce the usable setup interval; the server clock remains authoritative.

## v0.8 — Continuous scene and friends
Every newly revealed puzzle in daily, practice, unlimited and untimed modes receives a bounded 2.4-second setup window when motion is enabled. Existing rounds cannot restart their clocks. The title board rotates through practice-only FENs; the decorative ring uses a full standard 32-piece inventory. Settings include separate General, Gameplay and Board & pieces pages. Music is optional original synthesized ambient sound, not a third-party recording. Friend rooms are untimed standard chess using persistent SQLite state, server-side legal move validation, player invite links and read-only spectator links. Rooms poll for updates; no ratings, public matchmaking, chat or moderation are included. To play from different devices, both must reach the same hosted instance; the default Docker port is localhost-only. See deployment instructions before exposing it publicly.

For LAN testing only, set BESTMOVE_BIND to your host's LAN address (or 0.0.0.0 behind a firewall), recreate the service and open the same host address from both devices. For Internet play use HTTPS and a reverse proxy rather than opening the raw service to the Internet. Invite and spectator links share a private room code; a spectator link does not automatically claim a seat. Anyone with that code may explicitly request an empty seat. No public room discovery. Right-drag or Shift-click two squares to annotate with arrows; a normal click clears the annotations. Legal-move arrows can be enabled separately.

## v0.9 — One best move, human-readable feedback
Only the first stored engine-ranked move receives the Best move label. Near-equivalent alternatives are Excellent or Great; internal points and historical totals remain unchanged. Best-move counts and tie-breaks use the actual UCI identity rather than the score. For genuinely tied engine evaluations the existing deterministic order chooses one displayed best move, not a proof of unique superiority. The review explains verified chess features and continuations; Humanize opens a plain-English comparison, with optional follow-up coaching. Quiet positions where the available analysis cannot establish a reason are identified honestly. No new engine analysis or database migration required.

## v0.10 — Explanation quality and More
The home engine note uses the actual stored version/search metadata, not a hard-coded latest version. More links to independently verified chess training and quick-game sites. Dark-mode chosen/replay rows use contrasting foreground colors. The explanation benchmark checks real engine lines and compares shallow/deeper rankings; no benchmark modifies the position bank.

Run the read-only benchmark against your actual position bank:

    docker compose run --rm bestmove python -m bestmove.benchmark --stored --positions 80 --deeper 16 --output /app/runtime/explanation-audit.json

The audit reports legal replay and factual checks for each response, one unique top label per position, coach evidence references, output length, and changes to the first-ranked move under a deeper single-PV search. The latter is a sensitivity check, not a proof that the deeper engine is correct. CI runs a smaller fresh Stockfish audit, with a JSON artifact for manual review. Neither run updates stored scores or positions.

## Public domain (opt-in beta)
See [public deployment](docs/PUBLIC_DEPLOYMENT.md) for a Cloudflare Tunnel overlay that preserves the existing database, uses HTTPS cookies, and keeps the application port bound to localhost. Register a domain and create the tunnel before enabling it. The default local Compose setup remains unchanged.

## Move review grading (v0.11)
BestMove compares the stored top move and chosen move using expected result E = P(win) + 0.5 P(draw). Loss is 100 × max(0, E_best − E_chosen), in percentage points. Only rank 1 is Best move. For alternatives: Excellent <1, Great 1–<3, Good 3–<6, Okay 6–<10, Inaccuracy 10–<20, Mistake 20–<30, Blunder ≥30. A reported mate not found in another line is explained separately, rather than automatically escalating the grade of a still-winning move. These are BestMove's explicit product thresholds, not universal chess laws. Stored competition scores and leaderboard ordering are unchanged; classifications are derived anew from stored evaluations. The review shows the expected-result loss and provides toggleable replay buttons. Manual annotations accept any distinct squares, including empty squares; knight-shaped displacements are drawn as right-angle L arrows.

## v0.12 — Position-specific coaching and visual lessons
Reviews identify actual pieces, squares, attacks, checks, captures and subsequent exchanges from both stored legal continuations. The Show tab follows the same evidence on the board, with independently selectable lines, play/pause, previous/next and move buttons. It restores the prior review position when closed. The engine evaluation difference is stated separately from the tactical observations; geometric attacks are not guarantees of legal captures, and predicted replies are not assumed forced. No additional engine search or external language model is required; stored rankings remain unchanged.

## Daily completion (v0.13)
The fifth board retains its review, then View results opens a dedicated daily completion screen showing the total competition score out of 500, individual board grades and the best-move count. Three next actions: Infinite mode (existing endless practice), Menu (home), and Other (More directory). The completed daily button is disabled and shows the UTC countdown; the UI refreshes the server edition after rollover, including a position-bank availability check. Existing daily completion rules and scores are unchanged.

Daily completion refinement (v0.13.1): the results panel is a compact score and best-move count with three actions; no individual board breakdown or duplicated timer. The completed daily button is neutral gray in both themes, disabled, and has a separate next-five-boards countdown immediately above it.

## Daily schedule (v0.14)
All players share midnight Eastern Time (`America/Indiana/Indianapolis`), including DST. The API returns the exact next reset timestamp; browser refreshes never extend it. Refresh boards reloads the current server edition and progress, without rerolling or reopening a ranked attempt. On the host, `docker compose exec -T bestmove python -m bestmove.daily_admin refresh` selects five unused boards only if no one has started that edition; use `--tomorrow` to prepare the next edition. Replacement retires any previous assignment and preserves the reset timestamp. Existing date-keyed UTC history is retained, including any already assigned future edition during the timezone transition.

## Local operator CLI (v0.14.1)
Run `bash scripts/install-cli.sh` once from your checkout. The launcher is linked into ~/.local/bin, so repository updates also update the command. Add that directory to your shell PATH if necessary. Run `bestmove --help` anywhere. Use `bestmove --refresh` or `bestmove --refresh --tomorrow` for local board preparation, `--status`, `--update`, `--start`, `--stop`, `--restart`, `--logs`, or `--open`. The launcher preserves the existing container's public origin, secure-cookie and NLP settings on recreation unless explicitly overridden by the shell, binds the app to loopback, and manages only the app and the existing container named bestmove-ngrok. It never removes the database volume or creates a new tunnel. Board refresh is still blocked once an edition has a run and never changes midnight.

## v0.15 — Fresh five and perfect scores
The daily five remain fixed for everyone from midnight Eastern to midnight Eastern. Refresh boards opens a separate unranked five-position run drawn from the stored practice bank; each refresh excludes all five from the immediately preceding refresh, and the five within each run are unique. If the bank cannot supply five different positions, the request fails without changing the current set. Refreshing never changes daily progress, rankings, streaks or reset. `bestmove --refresh` opens the browser to start a fresh five using its existing session. `bestmove --refresh --tomorrow` prepares the canonical next edition idempotently. Only the exact engine top move earns 100; all other moves are capped at 99. An idempotent startup correction adjusts historical non-top 100-point rows to 99, preserving moves, grades, users and timestamps; leaderboard and profile totals follow the corrected stored scores. Close alternatives remain Excellent. The board bank is finite, so older practice positions may recur after a later refresh.

## v0.16 — Review evaluation rail
During review only, the board has a vertical black/white Stockfish rail on its left. The initial position and first move use stored mover-perspective scores converted to White's perspective; later positions use the optional browser Stockfish worker (depth 12), with cancellation and a small per-review cache. The label is signed from White's perspective, regardless of board orientation. The fill is a bounded visualization of centipawn advantage, not a win-probability estimate. Unavailable later evaluations are explicitly unknown. A reserved gutter keeps board geometry stable; selected rows, arrows and lesson highlights use subdued green/neutral colors rather than bright blue and gold.

### v0.16.1
Post-move review and lesson markers are now soft, theme-specific square tints beneath the pieces, rather than layered outlines. Focus squares are a little stronger than ordinary move-origin/destination shading. Light and dark mode use separate tint values and retain the selected board palette. Gameplay selection and the evaluation rail are unchanged.

### v0.16.2
Selected, destination and lesson-focus squares use a single near-black 2–3 px inset perimeter ring beneath the artwork in both light and dark mode. Duplicate focus outlines and colored review shading are removed. Versioned stylesheet URLs avoid stale colored highlights after deployment.

### v0.16.3
Only the current moving piece receives a black outline during review replay. A single automatic arrow leads to its destination, including L-shaped knight arrows. Both markers clear as the move is applied; paused/completed positions have no stale highlights. The automatic arrow is independent of optional gameplay hints; manual arrows remain available outside the demonstration. This applies to Show, forward PV stepping, My move and Best move. Gameplay and multiplayer selections are unchanged.

### v0.16.4
Replay uses an exclusive moving-piece marker and one source-to-destination arrow; stale manual annotations are cleared when replay starts, and square-level focus outlines/hint decorations are disabled in read-only review. A board-level travelling piece avoids clipped destination-cell animations. Move markers clear on arrival or cancellation. Browser regressions check all 64 computed square styles, consecutive white/black moves, old manual markings, and the absence of stale arrows or moving clones.

## v0.17 — Daily results scorecard
Six expressive score tiers: Pawn 0–149, Knight 150–249, Bishop 250–349, Rook 350–424, Queen 425–499, King 500. These are game result tiers, not Elo ratings. Results show the earned piece, peer score distribution (completed official runs only, excluding the player; ties not beaten), expandable move recap and rank guide, daily record and reset countdown. Fresh Five uses the same score tiers but no ranked record or comparison. The locked daily remains disabled with a separate results link. No scoring or scheduling changes.
