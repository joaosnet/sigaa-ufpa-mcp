# Proxy Docker Sob Demanda

> 70 nodes · cohesion 0.07

## Key Concepts

- **LazyProxy** (30 connections) — `proxy/sigaa_mcp_proxy.py`
- **sigaa_mcp_proxy.py** (24 connections) — `proxy/sigaa_mcp_proxy.py`
- **ImageManager** (14 connections) — `proxy/sigaa_mcp_proxy.py`
- **Backend** (12 connections) — `proxy/sigaa_mcp_proxy.py`
- **._ensure_backend()** (11 connections) — `proxy/sigaa_mcp_proxy.py`
- **log()** (11 connections) — `proxy/sigaa_mcp_proxy.py`
- **._initialize()** (9 connections) — `proxy/sigaa_mcp_proxy.py`
- **._refresh_manifest()** (8 connections) — `proxy/sigaa_mcp_proxy.py`
- **._recover()** (7 connections) — `proxy/sigaa_mcp_proxy.py`
- **._emit()** (7 connections) — `proxy/sigaa_mcp_proxy.py`
- **._error()** (7 connections) — `proxy/sigaa_mcp_proxy.py`
- **._exact_path()** (7 connections) — `proxy/sigaa_mcp_proxy.py`
- **_short_hash()** (7 connections) — `proxy/sigaa_mcp_proxy.py`
- **Path** (6 connections)
- **.wait_ready()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **ImageUnavailableError** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **._internal_request()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **._last_known_path()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **._load_manifest()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **._save_manifest()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **main()** (6 connections) — `proxy/sigaa_mcp_proxy.py`
- **.present()** (5 connections) — `proxy/sigaa_mcp_proxy.py`
- **._collect_manifest()** (5 connections) — `proxy/sigaa_mcp_proxy.py`
- **._forward()** (5 connections) — `proxy/sigaa_mcp_proxy.py`
- **.handle()** (5 connections) — `proxy/sigaa_mcp_proxy.py`
- *... and 45 more nodes in this community*

## Relationships

- [Testes do Proxy](Testes_do_Proxy.md) (12 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (2 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (1 shared connections)
- [Documentação e Visão Geral](Documentação_e_Visão_Geral.md) (1 shared connections)
- [Dependências FastMCP das Tools](Dependências_FastMCP_das_Tools.md) (1 shared connections)

## Source Files

- `proxy/sigaa_mcp_proxy.py`

## Audit Trail

- EXTRACTED: 162 (93%)
- INFERRED: 13 (7%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*