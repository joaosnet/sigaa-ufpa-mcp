# SIGAA UFPA MCP

<p align="center">
  <strong>Servidor MCP y Aplicaciones Interactivas para el Portal SIGAA de la UFPA</strong><br/>
  FastMCP 4.1 · Prefab UI · Playwright · Cero Consumo de Tokens Externos de IA
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> ·
  <a href="README.es.md"><strong>Español</strong></a>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="Demostración de SIGAA UFPA MCP con Login Visual, FastMCP Apps y noVNC" width="100%" />
</p>

Conecta clientes MCP (**Google Antigravity**, **Claude Desktop**, **Cursor**, **VS Code**) directamente con [sigaa.ufpa.br](https://sigaa.ufpa.br) mediante automatización determinista con Playwright, paneles interactivos `prefab-ui` e Inicio de Sesión Visual aislado en memoria RAM.

---

## Instalación Rápida (Docker Compose)

No se requiere archivo `.env`. Desde la raíz del proyecto, ejecute:

```bash
docker compose up -d --build
```

- **Endpoint MCP HTTP:** `http://localhost:8003/mcp`
- **Portal de Login Visual:** `http://localhost:8003/login` *(o invoque `abrir_login_sigaa` desde el chat)*
- **Navegador en Vivo (noVNC):** `http://localhost:6080` *(contraseña por defecto: `sigaa`)*

### Configurar el Cliente MCP (`mcp_config.json`)

**Bajo demanda (proxy liviano — ningún contenedor mientras está inactivo):**

Reemplace `/ruta/absoluta/a/sigaa-ufpa-mcp` por la ruta de su clon. El fragmento pasa `--env-file`, y `docker run` se niega a iniciar cuando ese archivo no existe; créelo una vez aunque quede vacío: `touch .env` en la raíz del repositorio ([variables opcionales](docs/es.md#variables-opcionales-env-y-pruebas)).

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--quiet", "python",
        "/ruta/absoluta/a/sigaa-ufpa-mcp/proxy/sigaa_mcp_proxy.py",
        "--image", "sigaa-ufpa-mcp:latest",
        "--pull", "ghcr.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--pull", "docker.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--idle", "300", "--",
        "docker", "run", "-i", "--rm", "--no-healthcheck", "--memory", "1g",
        "--entrypoint", "/app/.venv/bin/python",
        "--env-file", "/ruta/absoluta/a/sigaa-ufpa-mcp/.env",
        "-e", "MCP_TRANSPORT=stdio",
        "-e", "CHROME_HEADLESS=true",
        "-e", "BROWSER_IDLE_TIMEOUT_S=300",
        "-e", "DOWNLOAD_PATH=/app/downloads",
        "-v", "/ruta/absoluta/a/sigaa-ufpa-mcp/downloads:/app/downloads",
        "-v", "/ruta/absoluta/a/sigaa-ufpa-mcp/.sigaa_state:/app/.sigaa_state",
        "sigaa-ufpa-mcp:latest",
        "/app/server.py"
      ]
    }
  }
}
```

*Cada sesión de cliente MCP mantiene sus servidores vivos toda la sesión. `proxy/sigaa_mcp_proxy.py` (solo biblioteca estándar de Python) responde el descubrimiento (`initialize`, `tools/list`...) desde una caché, levanta el contenedor solo en la primera llamada real y lo detiene tras `--idle` segundos sin uso: una sesión inactiva cuesta ~18 MB en lugar de un contenedor de ~110 MiB. Apuntar `command` directamente a un Python 3.10+ en vez de `uv` ahorra otros ~17 MB por sesión.*

*Si una limpieza de Docker (`docker system prune -a`) borró la imagen, la sesión se abre igual con la lista de tools en caché y el proxy recupera la imagen en segundo plano: `docker pull` de cada referencia `--pull` (publicadas por GitHub Actions en cada push a `main`) y, si falla, `docker build` del repositorio.*

*O use `"url": "http://localhost:8003/mcp"` si ejecuta `docker compose up -d` de manera continua.*

---

## Instalación Local (Sin Docker)

Requiere **Python 3.12+** y [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync
uv run playwright install chromium

# Opción A: Servidor HTTP en http://localhost:8003/mcp
MCP_TRANSPORT=http uv run server.py

# Opción B: Servidor stdio para clientes de escritorio
uv run server.py
```

<details>
<summary><strong>Configuración local vía <code>stdio</code> (Claude Desktop / Cursor)</strong></summary>

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": ["--directory", "/ruta/absoluta/a/sigaa-ufpa-mcp", "run", "server.py"],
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

## Documentación Completa

La referencia técnica detallada, catálogo de herramientas, códigos de horario UFPA y variables opcionales están en [`docs/`](docs/README.md):

- [Guía Técnica Completa en Español](docs/es.md)
- [Architecture & Security (EN)](docs/architecture.md) · [Apps, Tools & Prompts (EN)](docs/tools-and-apps.md) · [Configuration & Drive (EN)](docs/configuration.md)

## Licencia

[MIT](pyproject.toml)
