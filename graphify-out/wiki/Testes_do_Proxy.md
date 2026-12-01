# Testes do Proxy

> 39 nodes · cohesion 0.13

## Key Concepts

- **test_proxy.py** (28 connections) — `tests/test_proxy.py`
- **Collector** (14 connections) — `tests/test_proxy.py`
- **FakeDocker** (12 connections) — `tests/test_proxy.py`
- **json** (11 connections)
- **.wait_for()** (10 connections) — `tests/test_proxy.py`
- **test_session_opens_from_last_known_manifest_and_recovers_image()** (10 connections) — `tests/test_proxy.py`
- **_mgr()** (9 connections) — `tests/test_proxy.py`
- **_proxy()** (8 connections) — `tests/test_proxy.py`
- **fake_mcp_backend.py** (6 connections) — `tests/fake_mcp_backend.py`
- **starts()** (6 connections) — `tests/test_proxy.py`
- **test_call_reports_unrecoverable_image()** (6 connections) — `tests/test_proxy.py`
- **test_call_starts_backend_then_idle_stops_and_restarts()** (6 connections) — `tests/test_proxy.py`
- **test_concurrent_sessions_download_once()** (6 connections) — `tests/test_proxy.py`
- **sys** (5 connections)
- **test_backend_crash_returns_error()** (5 connections) — `tests/test_proxy.py`
- **test_discovery_is_served_from_cache_without_backend()** (5 connections) — `tests/test_proxy.py`
- **test_image_unrecoverable_has_clear_error()** (5 connections) — `tests/test_proxy.py`
- **test_server_discover_before_initialize_does_not_start_container()** (5 connections) — `tests/test_proxy.py`
- **time** (5 connections)
- **main()** (4 connections) — `tests/fake_mcp_backend.py`
- **.inspect()** (4 connections) — `tests/test_proxy.py`
- **test_backend_unavailable_reports_error()** (4 connections) — `tests/test_proxy.py`
- **test_image_built_when_pulls_fail()** (4 connections) — `tests/test_proxy.py`
- **test_image_pulled_from_second_registry_and_retagged()** (4 connections) — `tests/test_proxy.py`
- **test_initialize_after_backend_started_with_other_params()** (4 connections) — `tests/test_proxy.py`
- *... and 14 more nodes in this community*

## Relationships

- [Proxy Docker Sob Demanda](Proxy_Docker_Sob_Demanda.md) (12 shared connections)
- [Sessão Playwright e Desligamento Ocioso](Sessão_Playwright_e_Desligamento_Ocioso.md) (4 shared connections)
- [Schemas e Componentes de UI](Schemas_e_Componentes_de_UI.md) (2 shared connections)
- [Configuração e Logging em Stderr](Configuração_e_Logging_em_Stderr.md) (2 shared connections)
- [Parsers do AVA](Parsers_do_AVA.md) (2 shared connections)
- [Helpers de Configuração do Drive](Helpers_de_Configuração_do_Drive.md) (1 shared connections)

## Source Files

- `tests/fake_mcp_backend.py`
- `tests/test_proxy.py`

## Audit Trail

- EXTRACTED: 99 (84%)
- INFERRED: 19 (16%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*