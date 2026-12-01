# Login Web e Autenticação

> 32 nodes · cohesion 0.11

## Key Concepts

- **web_login.py** (22 connections) — `sigaa_mcp/web_login.py`
- **EstadoSessao** (19 connections) — `sigaa_mcp/schemas.py`
- **register_web_routes()** (10 connections) — `sigaa_mcp/web_login.py`
- **test_web_login.py** (10 connections) — `tests/test_web_login.py`
- **logout_sigaa()** (9 connections) — `sigaa_mcp/auth.py`
- **_verify_csrf()** (6 connections) — `sigaa_mcp/web_login.py`
- **test_login_and_logout_post_with_csrf()** (6 connections) — `tests/test_web_login.py`
- **_parse_form_urlencoded()** (5 connections) — `sigaa_mcp/web_login.py`
- **login_route()** (5 connections) — `sigaa_mcp/web_login.py`
- **login_vinculo_route()** (5 connections) — `sigaa_mcp/web_login.py`
- **_render_login_html()** (5 connections) — `sigaa_mcp/web_login.py`
- **logout_route()** (4 connections) — `sigaa_mcp/web_login.py`
- **httpx** (3 connections)
- **_esc()** (3 connections) — `sigaa_mcp/web_login.py`
- **html** (2 connections)
- **Request** (2 connections)
- **secrets** (2 connections)
- **FastMCP** (2 connections)
- **asyncio** (2 connections)
- **test_health_and_login_portal_modern_web_compliance()** (2 connections) — `tests/test_web_login.py`
- **fake_auth()** (2 connections) — `tests/test_web_login.py`
- **fake_logout()** (2 connections) — `tests/test_web_login.py`
- **Log off from SIGAA, wipe volatile RAM credentials, delete saved cookies, and…** (1 connections) — `sigaa_mcp/auth.py`
- **Estado atual da sessão autenticada no SIGAA UFPA.** (1 connections) — `sigaa_mcp/schemas.py`
- **Local HTTP visual login portal (/login, /login/vinculo, /logout, /health) for…** (1 connections) — `sigaa_mcp/web_login.py`
- *... and 7 more nodes in this community*

## Relationships

- [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md) (15 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (4 shared connections)
- [Turma Virtual e Avisos/Atividades](Turma_Virtual_e_Avisos-Atividades.md) (4 shared connections)
- [App de Login Visual](App_de_Login_Visual.md) (2 shared connections)
- [Schemas e Componentes de UI](Schemas_e_Componentes_de_UI.md) (2 shared connections)
- [Servidor e Middlewares](Servidor_e_Middlewares.md) (2 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (1 shared connections)
- [Parsers, Frequência e Comparativo](Parsers,_Frequência_e_Comparativo.md) (1 shared connections)
- [Sessão Playwright e Desligamento Ocioso](Sessão_Playwright_e_Desligamento_Ocioso.md) (1 shared connections)

## Source Files

- `sigaa_mcp/auth.py`
- `sigaa_mcp/schemas.py`
- `sigaa_mcp/web_login.py`
- `tests/test_web_login.py`

## Audit Trail

- EXTRACTED: 74 (87%)
- INFERRED: 11 (13%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*