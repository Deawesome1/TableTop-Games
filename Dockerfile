FROM python:3.12-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends stockfish curl ca-certificates zstd tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ARG INSTALL_BROWSER_ENGINE=1
RUN if [ "$INSTALL_BROWSER_ENGINE" = 1 ]; then sh scripts/install-browser-engine.sh; fi
RUN useradd --create-home --uid 10001 bestmove && mkdir -p /app/runtime && chown -R bestmove:bestmove /app/runtime
USER bestmove
ENV BESTMOVE_DB=/app/runtime/bestmove-v02.db STOCKFISH_PATH=/usr/games/stockfish
EXPOSE 8000
CMD ["uvicorn", "bestmove.app:app", "--host", "0.0.0.0", "--port", "8000"]
