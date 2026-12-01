# SigaaSessionManager

> God node · 51 connections · `sigaa_mcp/session.py`

**Community:** [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md)

## Connections by Relation

### calls
- test_activity_postpones_shutdown() `EXTRACTED`
- test_browser_closes_when_idle_and_reopens() `EXTRACTED`
- test_idle_disabled() `EXTRACTED`

### contains
- session.py `EXTRACTED`

### imports
- academico.py `EXTRACTED`
- auth.py `EXTRACTED`
- frequencia.py `EXTRACTED`
- perfil.py `EXTRACTED`
- test_idle_shutdown.py `EXTRACTED`

### method
- .ensure_browser_page() `EXTRACTED`
- .close() `EXTRACTED`
- .lock() `EXTRACTED`
- ._shutdown_idle_browser_unlocked() `EXTRACTED`
- .save_storage_state_if_enabled() `EXTRACTED`
- .get_estado_sessao() `EXTRACTED`
- ._close_browser_unlocked() `EXTRACTED`
- .browser_running() `EXTRACTED`
- ._cancel_idle_timer() `EXTRACTED`
- ._arm_idle_timer() `EXTRACTED`
- ._idle_watchdog() `EXTRACTED`
- .preferred_matricula() `EXTRACTED`
- .set_ram_credentials() `EXTRACTED`
- .get_password_for_form() `EXTRACTED`
- .print_current_page_to_pdf() `EXTRACTED`
- .__init__() `EXTRACTED`
- .username() `EXTRACTED`
- .clear_ram_credentials() `EXTRACTED`
- .remove_saved_storage_state() `EXTRACTED`
- .has_credentials() `EXTRACTED`
- *…and 2 more `method` connection(s) not listed (lowest-degree first to go)*

### rationale_for
- Thread/task-safe singleton managing Playwright Chromium and SIGAA session state. `EXTRACTED`

### uses
- [ensure_authenticated_portal()](ensure_authenticated_portal.md) `INFERRED`
- [EstadoSessao](EstadoSessao.md) `INFERRED`
- _resolve_vinculo_if_needed() `INFERRED`
- authenticate_with_credentials() `INFERRED`
- select_vinculo() `INFERRED`
- baixar_historico_escolar_flow() `INFERRED`
- emitir_atestado_matricula_flow() `INFERRED`
- invoke_portal_menu() `INFERRED`
- obter_resumo_portal_flow() `INFERRED`
- comparar_disciplina_semestres_flow() `INFERRED`
- consultar_notas_frequencia_flow() `INFERRED`
- PerfilDiscenteResumo `INFERRED`
- consultar_frequencia_turmas_flow() `INFERRED`
- trocar_imagem_perfil_flow() `INFERRED`
- _refresh_portal_snapshot_unlocked() `INFERRED`
- logout_sigaa() `INFERRED`
- _buscar_turmas_componente_unlocked() `INFERRED`
- VinculoItem `INFERRED`
- restart_sigaa_session() `INFERRED`

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*