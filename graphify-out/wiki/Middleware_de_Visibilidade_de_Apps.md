# Middleware de Visibilidade de Apps

> 9 nodes · cohesion 0.22

## Key Concepts

- **AppOnlyVisibilityMiddleware** (5 connections) — `server.py`
- **.on_list_tools()** (4 connections) — `server.py`
- **atualizar_perfil_ui()** (4 connections) — `sigaa_mcp/apps/perfil_app.py`
- **Tool** (2 connections)
- **CallNext** (1 connections)
- **Middleware** (1 connections)
- **MiddlewareContext** (1 connections)
- **Enforce SEP-1865 app-only tool hiding even for legacy MCP clients without…** (1 connections) — `server.py`
- **Any** (1 connections)

## Relationships

- [Servidor e Middlewares](Servidor_e_Middlewares.md) (2 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (1 shared connections)
- [App Estúdio de Perfil](App_Estúdio_de_Perfil.md) (1 shared connections)

## Source Files

- `server.py`
- `sigaa_mcp/apps/perfil_app.py`

## Audit Trail

- EXTRACTED: 11 (92%)
- INFERRED: 1 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*