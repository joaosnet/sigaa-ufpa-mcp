# ensure_authenticated_portal()

> God node · 25 connections · `sigaa_mcp/auth.py`

**Community:** [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md)

## Connections by Relation

### calls
- [parse_portal_discente()](parse_portal_discente.md) `EXTRACTED`
- _resolve_vinculo_if_needed() `EXTRACTED`
- baixar_historico_escolar_flow() `EXTRACTED`
- emitir_atestado_matricula_flow() `EXTRACTED`
- invoke_portal_menu() `EXTRACTED`
- obter_resumo_portal_flow() `EXTRACTED`
- comparar_disciplina_semestres_flow() `EXTRACTED`
- consultar_notas_frequencia_flow() `EXTRACTED`
- _bypass_intermediate_screens() `EXTRACTED`
- AuthenticationRequiredError `EXTRACTED`
- _refresh_portal_snapshot_unlocked() `EXTRACTED`
- consultar_frequencia_turmas_flow() `EXTRACTED`
- trocar_imagem_perfil_flow() `EXTRACTED`
- restart_sigaa_session() `EXTRACTED`
- _is_portal_discente_ready() `EXTRACTED`
- _is_login_screen() `EXTRACTED`
- _extract_login_error() `EXTRACTED`

### contains
- auth.py `EXTRACTED`

### imports
- academico.py `EXTRACTED`
- frequencia.py `EXTRACTED`
- perfil.py `EXTRACTED`

### rationale_for
- Guarantee the Playwright page is authenticated and positioned on Portal do… `EXTRACTED`

### references
- Page `EXTRACTED`
- Any `EXTRACTED`

### uses
- [SigaaSessionManager](SigaaSessionManager.md) `INFERRED`

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*