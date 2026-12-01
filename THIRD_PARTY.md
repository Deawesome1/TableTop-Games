# Third-party licenses and data

- Original chess SVG sets are vendored unmodified from Lichess lila at bd2a3372721e205111039f6e09949c5024c18bd9. See static/pieces/CREDITS.txt, license texts there and https://github.com/lichess-org/lila/blob/bd2a3372721e205111039f6e09949c5024c18bd9/COPYING.md. Cburnett (Colin M. L. Burnett) and Merida (Armando Hernandez Marroquin) GPL-2.0-or-later; Chessnut (Alexis Luengas) Apache-2.0; Fantasy and Spatial (Maurizio Monge) MIT. GPL-3.0 is elected where applicable. No generated art. CSS palettes are original.
- python-chess / chess, Niklas Fiekas and contributors, GPL-3.0-or-later; https://github.com/niklasf/python-chess. Legacy SVG fallback uses its Cburnett pieces.
- Stockfish, GPL-3.0; https://github.com/official-stockfish/Stockfish. Installed from Debian package in Docker. Stockfish.js v19.0.1, GPL-3.0, from https://github.com/nmrugg/stockfish.js/tree/v19.0.1. Optional installer downloads the lite single-threaded JS/WASM. No engine binary is committed. When redistributing compiled images or WASM, satisfy GPL corresponding-source requirements, including appropriate weights and build materials.
- Lichess game and puzzle data exports: CC0, https://database.lichess.org/. No full dataset is bundled.
- Starter PGN consists of factual historical unannotated move scores: Opera Game, Game of the Century, Kasparov–Topalov, Immortal Game.
- FastAPI (MIT) and Uvicorn (BSD-3-Clause) are separately installed dependencies; see their distributions.
