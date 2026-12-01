# Public beta deployment

BestMove requires its Python API and a persistent SQLite database; GitHub Pages alone cannot run it. The public Compose overlay publishes only BestMove through an outbound Cloudflare Tunnel. Existing Docker volume, accounts, rooms and position bank remain in place. It opts into secure HTTPS cookies and restricts mutation origins to the chosen public hostname. The optional server-side Ollama coach is disabled in this configuration to avoid exposing private host compute to public requests; deterministic coaching still works.

## Domain and tunnel

1. Register an available domain through a registrar and add it to your Cloudflare account. Follow the registrar/Cloudflare instructions for authoritative DNS. Do not overwrite unrelated DNS records.
2. In Cloudflare Zero Trust create a remotely managed Cloudflare Tunnel. Copy the connector token into a private local file, never a Git commit or chat.
3. Add a published application route for your actual hostname (apex or subdomain) with service type HTTP and service URL `http://bestmove:8000`. The tunnel and app share the Compose network. Use the exact same hostname in the configuration below. Do not create a route for other home services.
4. In the repo, copy .env.public.example to .env.public, set your hostname/token, and protect the file with chmod 600. The public file is ignored by Git.

    BESTMOVE_BIND=127.0.0.1 docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml up -d --build --wait --wait-timeout 90

Check the tunnel connector status in Cloudflare and open your actual HTTPS domain. Verify healthz, guest play, account login, submitting moves, inviting a second player and spectating in separate browser sessions. Never expose port 8000 through router forwarding. The local HTTP URL is no longer intended for gameplay while HTTPS-only cookies and origin checks are enabled. A new hostname has a separate browser cookie scope; existing registered users can sign in but local guest sessions/preferences will not automatically transfer.

## Operations and safety

- Keep the machine and Docker running. Use one app instance with the existing SQLite volume; do not scale horizontally with independent volumes.
- Do not cache API or session responses at the edge. Enable HTTPS redirects and set rate limits for auth, room creation and excessive API polling in your Cloudflare account. Existing in-app auth rate limiting is conservative behind a proxy; validate behavior from multiple clients.
- Take consistent SQLite backups using the SQLite backup API, store backups outside the server, and test restores. Do not delete the volume.
- Use a separate deployment host for a larger launch. This configuration is a public beta, not a completed production security audit. Add monitoring, abuse limits, legal/privacy disclosures, and verify Stockfish/WASM redistribution obligations before broad distribution.
- Existing finite position pools need regular replenishment. Monitor remaining unused daily positions.
- Do not share connector credentials or commit .env.public. If leaked, rotate the token.

Rollback to local mode:

    docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml stop tunnel
    docker compose up -d --force-recreate --wait

Disable/remove the public route in Cloudflare if no longer needed. The database volume is retained.

References: https://developers.cloudflare.com/tunnel/get-started/ and https://developers.cloudflare.com/tunnel/concepts/routing/.
