# Sessão Playwright e Desligamento Ocioso

> 33 nodes · cohesion 0.09

## Key Concepts

- **test_mcp_server.py** (12 connections) — `tests/test_mcp_server.py`
- **_ActivityLock** (10 connections) — `sigaa_mcp/session.py`
- **test_idle_shutdown.py** (10 connections) — `tests/test_idle_shutdown.py`
- **asyncio** (7 connections)
- **.ensure_browser_page()** (7 connections) — `sigaa_mcp/session.py`
- **.close()** (6 connections) — `sigaa_mcp/session.py`
- **test_activity_postpones_shutdown()** (6 connections) — `tests/test_idle_shutdown.py`
- **test_browser_closes_when_idle_and_reopens()** (6 connections) — `tests/test_idle_shutdown.py`
- **test_idle_disabled()** (6 connections) — `tests/test_idle_shutdown.py`
- **pytest** (5 connections)
- **.lock()** (5 connections) — `sigaa_mcp/session.py`
- **._arm_idle_timer()** (4 connections) — `sigaa_mcp/session.py`
- **.browser_running()** (4 connections) — `sigaa_mcp/session.py`
- **._cancel_idle_timer()** (4 connections) — `sigaa_mcp/session.py`
- **test_resources_and_path_traversal_guard()** (4 connections) — `tests/test_mcp_server.py`
- **.acquire()** (3 connections) — `sigaa_mcp/session.py`
- **.release()** (3 connections) — `sigaa_mcp/session.py`
- **test_visual_login_auto_card_when_logged_out()** (3 connections) — `tests/test_mcp_server.py`
- **fixture** (2 connections)
- **MonkeyPatch** (2 connections)
- **.__aenter__()** (2 connections) — `sigaa_mcp/session.py`
- **.__aexit__()** (2 connections) — `sigaa_mcp/session.py`
- **short_idle()** (2 connections) — `tests/test_idle_shutdown.py`
- **test_cache_invalidation_on_session_change()** (2 connections) — `tests/test_mcp_server.py`
- **test_mcp_surface_and_zero_password_exposure()** (2 connections) — `tests/test_mcp_server.py`
- *... and 8 more nodes in this community*

## Relationships

- [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md) (14 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (5 shared connections)
- [Testes do Proxy](Testes_do_Proxy.md) (4 shared connections)
- [Servidor e Middlewares](Servidor_e_Middlewares.md) (2 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (2 shared connections)
- [Login Web e Autenticação](Login_Web_e_Autenticação.md) (1 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (1 shared connections)

## Source Files

- `sigaa_mcp/session.py`
- `tests/test_idle_shutdown.py`
- `tests/test_mcp_server.py`

## Audit Trail

- EXTRACTED: 64 (82%)
- INFERRED: 14 (18%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*