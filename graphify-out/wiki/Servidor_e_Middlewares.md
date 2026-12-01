# Servidor e Middlewares

> 21 nodes · cohesion 0.11

## Key Concepts

- **server.py** (39 connections) — `server.py`
- **create_mcp_server()** (6 connections) — `server.py`
- **server_lifespan()** (4 connections) — `server.py`
- **_background_http_warmup()** (3 connections) — `server.py`
- **FastMCP** (3 connections)
- **fastmcp_tools_base** (2 connections)
- **invalidate_response_cache()** (2 connections) — `server.py`
- **contextlib** (1 connections)
- **fastmcp_apps** (1 connections)
- **fastmcp_apps_config** (1 connections)
- **fastmcp_server_middleware** (1 connections)
- **fastmcp_server_middleware_caching** (1 connections)
- **fastmcp_server_middleware_error_handling** (1 connections)
- **fastmcp_server_middleware_response_limiting** (1 connections)
- **fastmcp_server_middleware_timing** (1 connections)
- **key_value_aio_stores_memory** (1 connections)
- **main()** (1 connections) — `server.py`
- **SIGAA UFPA MCP Server — FastMCP 4.1 + FastMCP Apps + Visual Login + Zero…** (1 connections) — `server.py`
- **Construct and wire the complete FastMCP 4.1 server instance.** (1 connections) — `server.py`
- **Purge all cached tool responses whenever login, vínculo switch, logout, or…** (1 connections) — `server.py`
- **Optional non-blocking session warmup in HTTP/Docker mode when credentials or…** (1 connections) — `server.py`

## Relationships

- [Parsers do AVA](Parsers_do_AVA.md) (4 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (4 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (3 shared connections)
- [App Explorador de Turmas](App_Explorador_de_Turmas.md) (2 shared connections)
- [Sessão Playwright e Desligamento Ocioso](Sessão_Playwright_e_Desligamento_Ocioso.md) (2 shared connections)
- [Login Web e Autenticação](Login_Web_e_Autenticação.md) (2 shared connections)
- [Middleware de Visibilidade de Apps](Middleware_de_Visibilidade_de_Apps.md) (2 shared connections)
- [Schemas e Componentes de UI](Schemas_e_Componentes_de_UI.md) (1 shared connections)
- [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md) (1 shared connections)
- [Prompts MCP](Prompts_MCP.md) (1 shared connections)
- [Helpers de Configuração do Drive](Helpers_de_Configuração_do_Drive.md) (1 shared connections)
- [App de Login Visual](App_de_Login_Visual.md) (1 shared connections)

## Source Files

- `server.py`

## Audit Trail

- EXTRACTED: 48 (98%)
- INFERRED: 1 (2%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*