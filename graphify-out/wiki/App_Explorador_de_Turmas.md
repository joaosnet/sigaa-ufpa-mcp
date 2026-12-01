# App Explorador de Turmas

> 30 nodes · cohesion 0.09

## Key Concepts

- **register_tools()** (23 connections) — `sigaa_mcp/tools.py`
- **listar_disciplinas_ofertadas_flow()** (14 connections) — `sigaa_mcp/flows/turmas.py`
- **exportar_horarios_csv_flow()** (11 connections) — `sigaa_mcp/flows/turmas.py`
- **abrir_explorador_turmas()** (9 connections) — `sigaa_mcp/apps/turmas_app.py`
- **buscar_ofertas_ui()** (6 connections) — `sigaa_mcp/apps/turmas_app.py`
- **exportar_csv_ui()** (5 connections) — `sigaa_mcp/apps/turmas_app.py`
- **_format_oferta_rows()** (4 connections) — `sigaa_mcp/apps/turmas_app.py`
- **Any** (3 connections)
- **_match_select_option()** (3 connections) — `sigaa_mcp/flows/turmas.py`
- **tool** (2 connections)
- **FastMCP** (2 connections)
- **exportar_horarios_csv()** (2 connections) — `sigaa_mcp/tools.py`
- **listar_atividades_pendentes()** (2 connections) — `sigaa_mcp/tools.py`
- **listar_avisos_turmas()** (2 connections) — `sigaa_mcp/tools.py`
- **listar_disciplinas_ofertadas()** (2 connections) — `sigaa_mcp/tools.py`
- **Context** (1 connections)
- **ToolResult** (1 connections)
- **ui** (1 connections)
- **Find best <option value='...'> inside a JSF <select> matching query without…** (1 connections) — `sigaa_mcp/flows/turmas.py`
- **Search offered classes in SIGAA UFPA and automatically detect schedule…** (1 connections) — `sigaa_mcp/flows/turmas.py`
- **Decode UFPA weekly schedule codes, check conflicts, and export UTF-8 CSV.** (1 connections) — `sigaa_mcp/flows/turmas.py`
- **Register all 13 model-facing SIGAA UFPA tools on the FastMCP server.** (1 connections) — `sigaa_mcp/tools.py`
- **baixar_historico_escolar()** (1 connections) — `sigaa_mcp/tools.py`
- **comparar_disciplina_semestres()** (1 connections) — `sigaa_mcp/tools.py`
- **consultar_frequencia_turmas()** (1 connections) — `sigaa_mcp/tools.py`
- *... and 5 more nodes in this community*

## Relationships

- [Turma Virtual e Avisos/Atividades](Turma_Virtual_e_Avisos-Atividades.md) (13 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (6 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (4 shared connections)
- [Parsers, Frequência e Comparativo](Parsers,_Frequência_e_Comparativo.md) (3 shared connections)
- [Schemas e Componentes de UI](Schemas_e_Componentes_de_UI.md) (2 shared connections)
- [Servidor e Middlewares](Servidor_e_Middlewares.md) (2 shared connections)
- [App de Login Visual](App_de_Login_Visual.md) (1 shared connections)

## Source Files

- `sigaa_mcp/apps/turmas_app.py`
- `sigaa_mcp/flows/turmas.py`
- `sigaa_mcp/tools.py`

## Audit Trail

- EXTRACTED: 64 (94%)
- INFERRED: 4 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*