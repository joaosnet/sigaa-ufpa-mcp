# App Painel Acadêmico e Tools

> 77 nodes · cohesion 0.05

## Key Concepts

- **SigaaSessionManager** (51 connections) — `sigaa_mcp/session.py`
- **auth.py** (38 connections) — `sigaa_mcp/auth.py`
- **ensure_authenticated_portal()** (25 connections) — `sigaa_mcp/auth.py`
- **_resolve_vinculo_if_needed()** (15 connections) — `sigaa_mcp/auth.py`
- **authenticate_with_credentials()** (14 connections) — `sigaa_mcp/auth.py`
- **select_vinculo()** (14 connections) — `sigaa_mcp/auth.py`
- **baixar_historico_escolar_flow()** (14 connections) — `sigaa_mcp/flows/academico.py`
- **emitir_atestado_matricula_flow()** (14 connections) — `sigaa_mcp/flows/academico.py`
- **invoke_portal_menu()** (13 connections) — `sigaa_mcp/auth.py`
- **obter_resumo_portal_flow()** (13 connections) — `sigaa_mcp/flows/academico.py`
- **abrir_painel_academico()** (12 connections) — `sigaa_mcp/apps/painel_app.py`
- **consultar_notas_frequencia_flow()** (12 connections) — `sigaa_mcp/flows/academico.py`
- **_bypass_intermediate_screens()** (11 connections) — `sigaa_mcp/auth.py`
- **PerfilDiscenteResumo** (11 connections) — `sigaa_mcp/schemas.py`
- **_refresh_portal_snapshot_unlocked()** (10 connections) — `sigaa_mcp/auth.py`
- **trocar_imagem_perfil_flow()** (10 connections) — `sigaa_mcp/flows/perfil.py`
- **parse_vinculos_html()** (9 connections) — `sigaa_mcp/parsers.py`
- **_report()** (8 connections) — `sigaa_mcp/flows/academico.py`
- **Page** (6 connections)
- **restart_sigaa_session()** (6 connections) — `sigaa_mcp/auth.py`
- **emitir_atestado_ui()** (5 connections) — `sigaa_mcp/apps/painel_app.py`
- **emitir_historico_ui()** (5 connections) — `sigaa_mcp/apps/painel_app.py`
- **filtrar_notas_ui()** (5 connections) — `sigaa_mcp/apps/painel_app.py`
- **_click_vinculo_on_page()** (5 connections) — `sigaa_mcp/auth.py`
- **_is_portal_discente_ready()** (5 connections) — `sigaa_mcp/auth.py`
- *... and 52 more nodes in this community*

## Relationships

- [Parsers, Frequência e Comparativo](Parsers,_Frequência_e_Comparativo.md) (36 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (23 shared connections)
- [Login Web e Autenticação](Login_Web_e_Autenticação.md) (15 shared connections)
- [Sessão Playwright e Desligamento Ocioso](Sessão_Playwright_e_Desligamento_Ocioso.md) (14 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (12 shared connections)
- [Turma Virtual e Avisos/Atividades](Turma_Virtual_e_Avisos-Atividades.md) (10 shared connections)
- [App de Login Visual](App_de_Login_Visual.md) (7 shared connections)
- [Schemas e Componentes de UI](Schemas_e_Componentes_de_UI.md) (3 shared connections)
- [Serviço Google Drive](Serviço_Google_Drive.md) (2 shared connections)
- [Servidor e Middlewares](Servidor_e_Middlewares.md) (1 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (1 shared connections)

## Source Files

- `sigaa_mcp/apps/painel_app.py`
- `sigaa_mcp/auth.py`
- `sigaa_mcp/flows/academico.py`
- `sigaa_mcp/flows/perfil.py`
- `sigaa_mcp/parsers.py`
- `sigaa_mcp/schemas.py`
- `sigaa_mcp/session.py`

## Audit Trail

- EXTRACTED: 237 (86%)
- INFERRED: 40 (14%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*