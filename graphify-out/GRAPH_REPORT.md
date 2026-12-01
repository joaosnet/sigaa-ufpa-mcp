# Graph Report - sigaa-ufpa-mcp  (2026-12-01)

## Corpus Check
- Corpus is ~34,491 words - fits in a single context window. You may not need a graph.

## Summary
- 768 nodes · 1773 edges · 37 communities (19 shown, 18 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 136 edges (avg confidence: 0.91)
- Token cost: 30,104 input · 5,238 output

## Community Hubs (Navigation)
- Turma Virtual e Avisos/Atividades
- Parsers, Frequência e Comparativo
- App Painel Acadêmico e Tools
- Proxy Docker Sob Demanda
- Workflow de Publicação da Imagem
- Testes do Proxy
- Sessão Playwright e Desligamento Ocioso
- Login Web e Autenticação
- Catálogo Docker MCP
- App Explorador de Turmas
- Schemas e Componentes de UI
- Parsers do AVA
- Serviço Docker Compose
- Servidor e Middlewares
- Dependências FastMCP das Tools
- Configuração e Logging em Stderr
- Helpers de Configuração do Drive
- App de Login Visual
- Serviço Google Drive
- Configuração de Deploy FastMCP
- Middleware de Visibilidade de Apps
- Documentação e Visão Geral
- Prompts MCP
- Configurações de Runtime
- Apps Interativos na Documentação
- App Estúdio de Perfil
- Configuração do Cliente MCP Local
- Demo Animada
- Documentação Técnica em Português
- Doc: Explorador de Turmas
- Doc: Estúdio de Perfil
- Metadados do Projeto

## God Nodes (most connected - your core abstractions)
1. `SigaaSessionManager` - 51 edges
2. `LazyProxy` - 30 edges
3. `ensure_authenticated_portal()` - 25 edges
4. `register_tools()` - 23 edges
5. `clean_ws()` - 21 edges
6. `GoogleDriveService` - 20 edges
7. `AvisoTurma` - 19 edges
8. `EstadoSessao` - 19 edges
9. `parse_portal_discente()` - 17 edges
10. `sigaa-ufpa` - 17 edges

## Surprising Connections (you probably didn't know these)
- `test_image_unrecoverable_has_clear_error()` --uses--> `ImageUnavailableError`  [INFERRED]
  tests/test_proxy.py → proxy/sigaa_mcp_proxy.py
- `_mgr()` --uses--> `ImageManager`  [INFERRED]
  tests/test_proxy.py → proxy/sigaa_mcp_proxy.py
- `_proxy()` --uses--> `LazyProxy`  [INFERRED]
  tests/test_proxy.py → proxy/sigaa_mcp_proxy.py
- `test_backend_unavailable_reports_error()` --uses--> `LazyProxy`  [INFERRED]
  tests/test_proxy.py → proxy/sigaa_mcp_proxy.py
- `test_call_reports_unrecoverable_image()` --uses--> `LazyProxy`  [INFERRED]
  tests/test_proxy.py → proxy/sigaa_mcp_proxy.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **FastMCP Interactive Apps** — autenticacao_sigaa_app, painel_academico_app, explorador_turmas_app, perfil_discente_app [EXTRACTED 1.00]

## Communities (37 total, 18 thin omitted)

### Community 0 - "Turma Virtual e Avisos/Atividades"
Cohesion: 0.05
Nodes (44): carregar_todas_turmas_unlocked(), consolidar_atividades(), consolidar_avisos(), _dedup(), _ir_para_secao(), _ler_noticias_unlocked(), ler_turma_unlocked(), ler_turmas_virtuais_flow() (+36 more)

### Community 1 - "Parsers, Frequência e Comparativo"
Cohesion: 0.05
Nodes (41): _abrir_turma_virtual(), anexar_frequencia_ao_boletim(), _buscar_turmas_componente_unlocked(), comparar_disciplina_semestres_flow(), consultar_frequencia_turmas_flow(), _goto(), _ler_frequencias_unlocked(), _resolver_disciplina() (+33 more)

### Community 2 - "App Painel Acadêmico e Tools"
Cohesion: 0.05
Nodes (26): abrir_painel_academico(), emitir_atestado_ui(), emitir_historico_ui(), filtrar_notas_ui(), authenticate_with_credentials(), _bypass_intermediate_screens(), _click_vinculo_on_page(), ensure_authenticated_portal() (+18 more)

### Community 3 - "Proxy Docker Sob Demanda"
Cohesion: 0.07
Nodes (11): Backend, default_cache_dir(), _docker(), image_id(), ImageManager, ImageUnavailableError, LazyProxy, progress() (+3 more)

### Community 4 - "Workflow de Publicação da Imagem"
Cohesion: 0.05
Nodes (38): concurrency, cancel-in-progress, group, env, DOCKERHUB_IMAGE, DOCKERHUB_TOKEN, DOCKERHUB_USERNAME, GHCR_IMAGE (+30 more)

### Community 5 - "Testes do Proxy"
Cohesion: 0.13
Nodes (22): main(), send(), Collector, FakeDocker, _mgr(), _proxy(), starts(), test_backend_crash_returns_error() (+14 more)

### Community 6 - "Sessão Playwright e Desligamento Ocioso"
Cohesion: 0.09
Nodes (9): _ActivityLock, short_idle(), test_activity_postpones_shutdown(), test_browser_closes_when_idle_and_reopens(), test_idle_disabled(), test_cache_invalidation_on_session_change(), test_mcp_surface_and_zero_password_exposure(), test_resources_and_path_traversal_guard() (+1 more)

### Community 7 - "Login Web e Autenticação"
Cohesion: 0.11
Nodes (14): logout_sigaa(), EstadoSessao, _esc(), _parse_form_urlencoded(), register_web_routes(), login_route(), login_vinculo_route(), logout_route() (+6 more)

### Community 8 - "Catálogo Docker MCP"
Cohesion: 0.06
Nodes (30): description, displayName, category, license, owner, tags, name, registry (+22 more)

### Community 9 - "App Explorador de Turmas"
Cohesion: 0.09
Nodes (12): abrir_explorador_turmas(), buscar_ofertas_ui(), exportar_csv_ui(), _format_oferta_rows(), exportar_horarios_csv_flow(), listar_disciplinas_ofertadas_flow(), _match_select_option(), register_tools() (+4 more)

### Community 10 - "Schemas e Componentes de UI"
Cohesion: 0.11
Nodes (15): AtestadoResumo, DisciplinaOfertada, HistoricoResumo, HorariosExportadosResumo, ResultadoTrocaPerfil, build_atestado_prefab_app(), build_atividades_prefab_app(), build_auth_prefab_app() (+7 more)

### Community 12 - "Serviço Docker Compose"
Cohesion: 0.09
Nodes (21): context, dockerfile, interval, retries, start_period, test, timeout, networks (+13 more)

### Community 13 - "Servidor e Middlewares"
Cohesion: 0.11
Nodes (4): _background_http_warmup(), create_mcp_server(), invalidate_response_cache(), server_lifespan()

### Community 15 - "Configuração e Logging em Stderr"
Cohesion: 0.17
Nodes (5): configure_stderr_logging(), _env_bool(), _InterceptHandler, _parse_timeout_ms(), _resolve_download_dir()

### Community 16 - "Helpers de Configuração do Drive"
Cohesion: 0.17
Nodes (5): get_drive_config(), is_drive_configured(), register_resources(), resource_drive_images(), resource_status_init()

### Community 17 - "App de Login Visual"
Cohesion: 0.26
Nodes (6): abrir_login_sigaa(), autenticar_credenciais_ui(), build_login_required_tool_result(), encerrar_sessao_ui(), selecionar_vinculo_ui(), build_dual_tool_result()

### Community 19 - "Configuração de Deploy FastMCP"
Cohesion: 0.18
Nodes (10): deployment, host, log_level, port, transport, $schema, source, entrypoint (+2 more)

### Community 21 - "Documentação e Visão Geral"
Cohesion: 0.25
Nodes (4): Architecture, Security & Testing, Configuration & Drive, Apps, Tools & Prompts, SIGAA UFPA MCP

### Community 24 - "Apps Interativos na Documentação"
Cohesion: 0.50
Nodes (4): AutenticacaoSigaaApp, Documentación Técnica (ES), PainelAcademicoApp, SigaaSessionManager

## Knowledge Gaps
- **9 isolated node(s):** `uv`, `sigaa-ufpa-mcp`, `SIGAA UFPA MCP Demo`, `Documentación Técnica (ES)`, `Documentação Técnica (PT-BR)` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 331 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `SigaaSessionManager` connect `App Painel Acadêmico e Tools` to `Turma Virtual e Avisos/Atividades`, `Parsers, Frequência e Comparativo`, `Sessão Playwright e Desligamento Ocioso`, `Login Web e Autenticação`, `Parsers do AVA`?**
  _High betweenness centrality (0.080) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `SigaaSessionManager` (e.g. with `authenticate_with_credentials()` and `ensure_authenticated_portal()`) actually correct?**
  _`SigaaSessionManager` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `uv`, `sigaa-ufpa-mcp`, `SIGAA UFPA MCP Demo` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Turma Virtual e Avisos/Atividades` be split into smaller, more focused modules?**
  _Cohesion score 0.05418227215980025 - nodes in this community are weakly interconnected._
- **Why does `LazyProxy` connect `Proxy Docker Sob Demanda` to `Testes do Proxy`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `LazyProxy` (e.g. with `_proxy()` and `test_backend_unavailable_reports_error()`) actually correct?**
  _`LazyProxy` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `Parsers, Frequência e Comparativo` be split into smaller, more focused modules?**
  _Cohesion score 0.05198537095088819 - nodes in this community are weakly interconnected._