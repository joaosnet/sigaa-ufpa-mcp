# SIGAA UFPA MCP

<p align="center">
  <strong>Servidor MCP e Aplicativos Interativos para o Portal SIGAA da UFPA</strong><br/>
  FastMCP 4.1 · Prefab UI · Playwright · Zero Gasto de Tokens de Outra IA
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.pt-BR.md"><strong>Português (Brasil)</strong></a> ·
  <a href="README.es.md">Español</a>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="Demonstração do SIGAA UFPA MCP com Login Visual, FastMCP Apps e noVNC" width="100%" />
</p>

Conecta clientes MCP (**Google Antigravity**, **Claude Desktop**, **Cursor**, **VS Code**) diretamente ao [sigaa.ufpa.br](https://sigaa.ufpa.br) com automação determinística via Playwright, painéis interativos `prefab-ui` e Login Visual isolado em memória RAM.

---

## Instalação Rápida (Docker Compose)

Não é necessário criar arquivo `.env`. Na raiz do repositório, execute:

```bash
docker compose up -d --build
```

- **Endpoint MCP HTTP:** `http://localhost:8003/mcp`
- **Portal de Login Visual:** `http://localhost:8003/login` *(ou chame `abrir_login_sigaa` direto no chat)*
- **Navegador ao Vivo (noVNC):** `http://localhost:6080` *(senha padrão: `sigaa`)*

### Cadastrar no Cliente MCP (`mcp_config.json`)

**Sob demanda (proxy leve — nenhum container enquanto ocioso):**

Troque `/caminho/absoluto/para/sigaa-ufpa-mcp` pelo caminho do seu clone. O trecho passa `--env-file`, e o `docker run` se recusa a iniciar quando esse arquivo não existe; crie-o uma vez, mesmo que fique vazio: `touch .env` na raiz do repositório ([variáveis opcionais](docs/pt-BR.md#variáveis-opcionais-env-e-testes)).

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--quiet", "python",
        "/caminho/absoluto/para/sigaa-ufpa-mcp/proxy/sigaa_mcp_proxy.py",
        "--image", "sigaa-ufpa-mcp:latest",
        "--pull", "ghcr.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--pull", "docker.io/joaosnet/sigaa-ufpa-mcp:latest",
        "--idle", "300", "--",
        "docker", "run", "-i", "--rm", "--no-healthcheck", "--memory", "1g",
        "--entrypoint", "/app/.venv/bin/python",
        "--env-file", "/caminho/absoluto/para/sigaa-ufpa-mcp/.env",
        "-e", "MCP_TRANSPORT=stdio",
        "-e", "CHROME_HEADLESS=true",
        "-e", "BROWSER_IDLE_TIMEOUT_S=300",
        "-e", "DOWNLOAD_PATH=/app/downloads",
        "-v", "/caminho/absoluto/para/sigaa-ufpa-mcp/downloads:/app/downloads",
        "-v", "/caminho/absoluto/para/sigaa-ufpa-mcp/.sigaa_state:/app/.sigaa_state",
        "sigaa-ufpa-mcp:latest",
        "/app/server.py"
      ]
    }
  }
}
```

*Cada sessão de cliente MCP mantém seus servidores vivos a sessão inteira. O `proxy/sigaa_mcp_proxy.py` (só biblioteca padrão do Python) responde a descoberta (`initialize`, `tools/list`...) a partir de um cache, sobe o container apenas na primeira chamada real e o encerra após `--idle` segundos sem uso: uma sessão ociosa custa ~18 MB em vez de um container de ~110 MiB. Apontar `command` direto para um Python 3.10+ em vez do `uv` economiza mais ~17 MB por sessão.*

*Se uma limpeza do Docker (`docker system prune -a`) apagou a imagem, a sessão abre mesmo assim pela lista de tools em cache e o proxy recupera a imagem em segundo plano: `docker pull` de cada referência `--pull` (publicadas pelo GitHub Actions a cada push na `main`) e, se falhar, `docker build` do repositório.*

*Ou utilize `"url": "http://localhost:8003/mcp"` caso execute `docker compose up -d` de forma contínua.*

---

## Instalação Local (Sem Docker)

Requer **Python 3.12+** e [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync
uv run playwright install chromium

# Opção A: Servidor HTTP em http://localhost:8003/mcp
MCP_TRANSPORT=http uv run server.py

# Opção B: Servidor stdio para clientes desktop locais
uv run server.py
```

<details>
<summary><strong>Configuração local via <code>stdio</code> (Claude Desktop / Cursor)</strong></summary>

```json
{
  "mcpServers": {
    "sigaa-ufpa": {
      "command": "uv",
      "args": ["--directory", "/caminho/absoluto/para/sigaa-ufpa-mcp", "run", "server.py"],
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

## Documentação Completa

Todos os detalhes técnicos, catálogo de tools, códigos de horário da UFPA e configurações avançadas estão em [`docs/`](docs/README.md):

- [Guia Técnico Completo em Português](docs/pt-BR.md)
- [Architecture & Security (EN)](docs/architecture.md) · [Apps, Tools & Prompts (EN)](docs/tools-and-apps.md) · [Configuration & Drive (EN)](docs/configuration.md)

## Licença

[MIT](pyproject.toml)
