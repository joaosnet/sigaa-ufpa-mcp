# Configuração e Logging em Stderr

> 16 nodes · cohesion 0.17

## Key Concepts

- **config.py** (27 connections) — `sigaa_mcp/config.py`
- **os** (11 connections)
- **configure_stderr_logging()** (5 connections) — `sigaa_mcp/config.py`
- **_InterceptHandler** (4 connections) — `sigaa_mcp/config.py`
- **logging** (3 connections)
- **_resolve_download_dir()** (3 connections) — `sigaa_mcp/config.py`
- **_env_bool()** (2 connections) — `sigaa_mcp/config.py`
- **.emit()** (2 connections) — `sigaa_mcp/config.py`
- **_parse_timeout_ms()** (2 connections) — `sigaa_mcp/config.py`
- **dataclasses** (1 connections)
- **dotenv** (1 connections)
- **LogRecord** (1 connections)
- **Path** (1 connections)
- **Centralized typed configuration and runtime settings for SIGAA UFPA MCP.** (1 connections) — `sigaa_mcp/config.py`
- **Redirect standard library logging into Loguru on stderr (never stdout).** (1 connections) — `sigaa_mcp/config.py`
- **Ensure 100% of logs go exclusively to sys.stderr to keep stdio JSON-RPC pure.** (1 connections) — `sigaa_mcp/config.py`

## Relationships

- [Parsers do AVA](Parsers_do_AVA.md) (8 shared connections)
- [Servidor e Middlewares](Servidor_e_Middlewares.md) (3 shared connections)
- [Helpers de Configuração do Drive](Helpers_de_Configuração_do_Drive.md) (2 shared connections)
- [Testes do Proxy](Testes_do_Proxy.md) (2 shared connections)
- [Turma Virtual e Avisos/Atividades](Turma_Virtual_e_Avisos-Atividades.md) (2 shared connections)
- [Sessão Playwright e Desligamento Ocioso](Sessão_Playwright_e_Desligamento_Ocioso.md) (2 shared connections)
- [Proxy Docker Sob Demanda](Proxy_Docker_Sob_Demanda.md) (1 shared connections)
- [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md) (1 shared connections)
- [Parsers, Frequência e Comparativo](Parsers,_Frequência_e_Comparativo.md) (1 shared connections)
- [Login Web e Autenticação](Login_Web_e_Autenticação.md) (1 shared connections)
- [Configurações de Runtime](Configurações_de_Runtime.md) (1 shared connections)

## Source Files

- `sigaa_mcp/config.py`

## Audit Trail

- EXTRACTED: 45 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*