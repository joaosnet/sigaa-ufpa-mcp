# SIGAA UFPA MCP

<p align="center">
  <strong>MCP Server & Interactive Apps for UFPA's SIGAA Academic Portal</strong><br/>
  FastMCP 4.1 · Prefab UI · Playwright · Zero External AI Token Cost
</p>

<p align="center">
  <a href="README.md"><strong>English</strong></a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> ·
  <a href="README.es.md">Español</a>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="SIGAA UFPA MCP live demo with Visual Login, FastMCP Apps, and noVNC" width="100%" />
</p>

Connects MCP clients (**Google Antigravity**, **Claude Desktop**, **Cursor**, **VS Code**) directly to [sigaa.ufpa.br](https://sigaa.ufpa.br) using deterministic Playwright automation, interactive `prefab-ui` dashboards, and RAM-isolated Visual Login.

---

## Quick Start (Docker Compose)

No `.env` file is required. Run from the repository root:

```bash
docker compose up -d --build
```

- **MCP HTTP Endpoint:** `http://localhost:8003/mcp`
- **Visual Login Portal:** `http://localhost:8003/login` *(or run `abrir_login_sigaa` inside your chat)*
- **Live Browser (noVNC):** `http://localhost:6080` *(default password: `sigaa`)*

### Connect Your MCP Client (`mcp_config.json`)

**On-Demand (lazy proxy — no container while idle):**

Replace `/absolute/path/to/sigaa-ufpa-mcp` with your clone's path. The snippet passes `--env-file`, and `docker run` refuses to start when that file is missing, so create it once even if you leave it empty: `touch .env` in the repository root ([optional variables](docs/configuration.md)).

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--quiet", "python",
        "/absolute/path/to/sigaa-ufpa-mcp/proxy/sigaa_mcp_proxy.py",
        "--image", "sigaa-ufpa-mcp:latest",
        "--pull", "ghcr.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--pull", "docker.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--idle", "300", "--",
        "docker", "run", "-i", "--rm", "--no-healthcheck", "--memory", "1g",
        "--entrypoint", "/app/.venv/bin/python",
        "--env-file", "/absolute/path/to/sigaa-ufpa-mcp/.env",
        "-e", "MCP_TRANSPORT=stdio",
        "-e", "CHROME_HEADLESS=true",
        "-e", "BROWSER_IDLE_TIMEOUT_S=300",
        "-e", "DOWNLOAD_PATH=/app/downloads",
        "-v", "/absolute/path/to/sigaa-ufpa-mcp/downloads:/app/downloads",
        "-v", "/absolute/path/to/sigaa-ufpa-mcp/.sigaa_state:/app/.sigaa_state",
        "sigaa-ufpa-mcp:latest",
        "/app/server.py"
      ]
    }
  }
}
```

*Every MCP client session keeps its servers alive for the whole session. `proxy/sigaa_mcp_proxy.py` (Python standard library only) answers discovery (`initialize`, `tools/list`...) from a cache, starts the container only on the first real call, and stops it after `--idle` seconds without use: an idle session costs ~18 MB instead of a ~110 MiB container. Pointing `command` straight at a Python 3.10+ interpreter instead of `uv` saves another ~17 MB per session.*

*If a Docker cleanup (`docker system prune -a`) removed the image, the session still opens from the cached tool list and the proxy restores the image in the background: `docker pull` from each `--pull` reference (published by GitHub Actions on every push to `main`), falling back to `docker build` of the repository.*

*Or use `"url": "http://localhost:8003/mcp"` if running `docker compose up -d` continuously.*

---

## Local Installation (Without Docker)

Requires **Python 3.12+** and [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync
uv run playwright install chromium

# Option A: HTTP server on http://localhost:8003/mcp
MCP_TRANSPORT=http uv run server.py

# Option B: stdio server for desktop clients
uv run server.py
```

<details>
<summary><strong>Local <code>stdio</code> Client Snippet (Claude Desktop / Cursor)</strong></summary>

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/sigaa-ufpa-mcp", "run", "server.py"],
      "env": {
        "MCP_TRANSPORT": "stdio",
        "CHROME_HEADLESS": "true"
      }
    }
  }
}
```
</details>

---

## Documentation

Full technical reference is available in [`docs/`](docs/README.md):

- [Architecture, Visual Login Security & Testing](docs/architecture.md)
- [FastMCP Apps, Tools, Prompts, Resources & UFPA Schedule Codes](docs/tools-and-apps.md)
- [Environment Variables, Session Persistence & Google Drive](docs/configuration.md)

## License

[MIT](pyproject.toml)
