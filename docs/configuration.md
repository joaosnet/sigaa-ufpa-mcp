# Configuration & Optional Integrations

[← Back to README](../README.md) · [Português](pt-BR.md) · [Español](es.md)

## Optional Environment Variables (`.env`)

No `.env` file is required when signing in through `abrir_login_sigaa` or `http://localhost:8003/login`. Create a `.env` file in the repository root, with one `KEY=value` per line (no quotes), only if you want unattended auto-login, Google Drive integration or to change a default below. The on-demand proxy snippet in the README passes it to `docker run --env-file`, which refuses to start when the file does not exist, so that setup needs the file even if it stays empty (`touch .env`):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SIGAA_USERNAME` | *(empty)* | Optional SIGAA login (leave empty to use Visual Login) |
| `SIGAA_PASSWORD` | *(empty)* | Optional SIGAA password (leave empty to use Visual Login) |
| `SIGAA_MATRICULA` | *(empty)* | Preferred registration number when the account has multiple vínculos |
| `MCP_TRANSPORT` | `stdio` | `stdio` (desktop clients) or `http` (Docker / URL clients) |
| `MCP_SERVER_HOST` | `0.0.0.0` | Bind address in HTTP mode |
| `MCP_SERVER_PORT` | `8003` | HTTP port for `/mcp`, `/login`, and `/health` |
| `CHROME_HEADLESS` | `true` (`false` in Docker) | Headless locally or visible inside Docker's Xvfb/noVNC |
| `BROWSER_TIMEOUT_MS` | `45000` | Playwright navigation timeout in milliseconds |
| `BROWSER_IDLE_TIMEOUT_S` | `300` | Seconds without tool calls before Chromium is closed to free RAM/CPU (cookies stay in RAM, next call resumes the session). `0` disables |
| `SIGAA_PROXY_IDLE_S` | `300` | Lazy proxy only (`proxy/sigaa_mcp_proxy.py`): seconds without MCP traffic before the container is stopped (same as `--idle`; `0` keeps it until the session ends). The manifest cache lives in `%LOCALAPPDATA%/sigaa-mcp-proxy` (or `~/.cache/sigaa-mcp-proxy`) and refreshes when the image ID changes |
| `VNC_PASSWORD` | `sigaa` | Password for noVNC (`:6080`) and x11vnc (`:5900`) inside Docker |
| `DOWNLOAD_PATH` | `./downloads` | Output folder for generated PDFs and CSVs |
| `STORAGE_STATE_PATH` | `.sigaa_state/storage_state.json` | Optional cookie file (`0600`) when *"Keep session active"* is checked |
| `DRIVE_FOLDER_ID` | *(empty)* | Optional Google Drive folder ID for uploads and profile images |
| `DRIVE_CLIENT_SECRETS_PATH` | `client_secrets.json` | Path to Google OAuth 2.0 client secrets JSON |
| `DRIVE_TOKEN_PATH` | `token.json` | Path to cached Google OAuth 2.0 user token |

## Docker Ports & Volumes

When running `docker compose up -d --build`:

- **`8003`** — Streamable HTTP MCP endpoint (`/mcp`), Visual Login portal (`/login`), and healthcheck (`/health`).
- **`6080`** — Live browser view via noVNC (`http://localhost:6080/vnc.html?autoconnect=1&password=sigaa`).
- **`5900`** — Raw VNC port (`x11vnc`).
- **`./downloads`** — Mounted to `/app/downloads` so generated PDFs and CSVs appear directly on your host machine.
- **`./.sigaa_state`** — Mounted to `/app/.sigaa_state` for optional browser cookie persistence across container restarts.

## Optional Google Drive Integration

1. Create an OAuth 2.0 Desktop Client in Google Cloud Console with the **Google Drive API** enabled and save the JSON as `client_secrets.json` in the project root.
2. Set `DRIVE_FOLDER_ID` in `.env` to the target Google Drive folder ID.
3. Pass `enviar_drive=True` to `baixar_historico_escolar`, `emitir_atestado_matricula`, or `exportar_horarios_csv`, or browse Drive images via `resource://drive-images` and `abrir_estudio_perfil`.

All credential and session files (`.env`, `client_secrets.json`, `token.json`, `.sigaa_state/`) are excluded by both `.gitignore` and `.dockerignore`.

## Image publishing and recovery

`.github/workflows/docker-publish.yml` builds the image on every push to `main` (code changes only) and pushes it to:

| Registry | Reference | Requirement |
| :--- | :--- | :--- |
| GitHub Container Registry | `ghcr.io/joaosnet/sigaa-ufpa-mcp:latest` (+ `sha-<commit>`) | None (workflow `GITHUB_TOKEN`). Set the package visibility to **Public** once so clients can pull without logging in |
| Docker Hub | `docker.io/joaosnet/sigaa-ufpa-mcp:latest` (+ `sha-<commit>`) | Repository secret `DOCKERHUB_TOKEN` (Docker Hub access token with *Read & Write*). Without it the job publishes to GHCR only. This is the image the Docker MCP catalog (`catalogo_docker_sigaa_ufpa.yaml`) uses |

When the local `--image` is missing (for example after `docker system prune -a`, which also deletes the build cache), the lazy proxy:

1. keeps answering `initialize`/`tools/list` from the last-known manifest, so sessions open instantly;
2. starts recovering the image in the background as soon as a session opens: `docker pull` of each `--pull` reference in order (re-tagged as `--image`), then `docker build` of `--build-context` (defaults to the repository that contains the proxy);
3. serializes the recovery across Claude Code, Antigravity and any other session with a lock file in the cache directory, so the image is downloaded only once;
4. sends `notifications/progress` to a waiting call and `notifications/tools/list_changed` if the recovered image exposes different tools.

