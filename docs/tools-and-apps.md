# FastMCP Apps, Tools, Prompts & Resources

[← Back to README](../README.md) · [Português](pt-BR.md) · [Español](es.md)

## Interactive FastMCP Apps (`@app.ui`)

Preview locally with `uv run fastmcp dev apps server.py` or open directly inside any MCP Apps host:

| App Provider | Entry Tool | Description |
| :--- | :--- | :--- |
| `AutenticacaoSigaaApp` | `abrir_login_sigaa` | Masked password sign-in (`app-only` callback hidden from LLMs), multi-vínculo selector, cookie persistence toggle, and logout. Returned automatically when a protected tool is called while signed out. |
| `PainelAcademicoApp` | `abrir_painel_academico` | Tabbed student dashboard with academic indices (`CRG`, `MC`, `IEA`), enrolled classes, filterable grade/attendance tables, notices, and one-click PDF generation. |
| `ExploradorTurmasApp` | `abrir_explorador_turmas` | Searches UFPA course offerings across shifts (`M`/`T`/`N`), highlights timetable collisions against your current classes, and exports your schedule as CSV. |
| `PerfilDiscenteApp` | `abrir_estudio_perfil` | Validates, simulates (`dry_run=True`), or applies a new profile picture (local file, HTTPS URL, or Google Drive ID) and bio. |

## 10 Model-Facing Tools

Every tool returns a dual `ToolResult`: structured UTF-8 JSON in `content[0].text` for the model and an interactive `Prefab` UI view in `structured_content`.

| Tool | Safety | Description |
| :--- | :---: | :--- |
| `consultar_novidades(semestre=None, desde=None, idade_maxima_min=60, incluir_diploma=True)` | Read-only | Start here. One pass over the latest semester (or `semestre`) that returns only what changed: grades, concepts, absences, attendance, announcements with their text, files, tasks, quizzes, exams, new classes and the diploma, plus everything still open. `desde` picks the start (the last 7 days by default, 30 at most); the first reading saves the state and returns counts. Answers without opening SIGAA while the last complete reading is newer than `idade_maxima_min` minutes (`0` reads again). The state, with grades and announcements, stays in `.sigaa_state/novidades.json`, even after `encerrar_sessao`. JSON only, no screen. |
| `baixar_historico_escolar(enviar_drive=False)` | Read-only | Downloads the official *Histórico Escolar* PDF and extracts `CRG`, `MC`, `IEA`, credit hours, and pending mandatory courses. |
| `emitir_atestado_matricula(enviar_drive=False)` | Read-only | Emits the *Atestado de Matrícula* (with automatic supplemental-period fallback), saves the PDF via CDP, and parses enrolled classes + verification code. |
| `consultar_diploma()` | Read-only | Progress of the diploma: document validation requests (date, status and documents), whether the *Alunos Aptos a Colar Grau* list was published and what your own row says, and whether there is a digital diploma. Never creates or cancels a request, never shows data of other students. JSON only, no screen. |
| `consultar_notas_frequencia(semestre=None, incluir_frequencia_turma=True)` | Read-only | Extracts UFPA grades/concepts (`E`, `B`, `R`, `I`, `S`), unit evaluations, absences, and status of the latest semester (default), of `semestre`, or of every one (`'todos'`). `faltas` is the consolidated **boletim** count; rows of the queried semester (the latest one with `'todos'`) also get `frequencia_turma`, the up-to-date count from the turma virtual, without the per-lesson log. |
| `consultar_frequencia_turmas(disciplina=None, semestre=None)` | Read-only | Reads each turma virtual's *Mapa de Frequências* (most up-to-date source): presences, lessons given, absences, % attendance, absence limit (25% of CH), remaining absences, risk flag, and per-lesson log. Latest semester by default, or `semestre`/`'todos'`. |
| `comparar_disciplina_semestres(disciplina, semestres=None)` | Read-only | Compares one discipline (name or code) across semesters, taken or not: offered classes, teachers, schedules, seats and occupancy, plus your own boletim result where you took it. |
| `listar_atividades_pendentes(incluir_concluidas=False, semestre=None, disciplina=None)` | Read-only | Scans the student portal and each virtual classroom (*AVA*, resolved via *Todas as Turmas Virtuais*) for tasks, quizzes and scheduled exams. An empty result carries an `observacao` saying that nothing is pending, only when every section was read. |
| `exportar_horarios_csv(enviar_drive=False)` | Read-only | Decodes UFPA schedule strings into 50-minute weekly slots, checks for overlaps, and writes a UTF-8 CSV to `./downloads`. |
| `listar_avisos_turmas(disciplina_filtro=None, limite_por_turma=5, semestre=None, ler_texto=True)` | Read-only | Collects professor announcements from the portal and from each virtual classroom (*AVA*) news section, with the full text. Classes come from *Todas as Turmas Virtuais* (latest semester by default, or `semestre`/`'todos'`), so it works even when the portal shows no classes for the current term. |
| `ler_turma_virtual(disciplina=None, semestre=None, secoes=None, limite_noticias=5, ler_texto_noticias=True)` | Read-only | Reads a virtual classroom (latest semester by default, or `semestre`/`'todos'`): lesson topics with their materials, news (full text), files, references, exams, tasks and quizzes, plus the *Última Notícia* box. `secoes` picks a subset. |
| `listar_participantes_turmas(disciplina=None, semestre=None, papel=None, incluir_por_turma=False)` | Read-only | Lists the people of your virtual classrooms (classmates, teachers and monitors) without repeating who is in more than one, and says which classes you share with each. Latest semester by default, or `semestre`/`'todos'`. `papel` keeps only `discente`, `docente` or `monitor`; `incluir_por_turma` adds the list of each class. JSON only, no screen. Personal data of other people: do not publish the answer. |
| `baixar_arquivos_turma(disciplina=None, semestre=None, destino=None, filtro_titulo=None, sobrescrever=False)` | Local write | Downloads every file in the virtual classroom *Arquivos* section with its original name into `<destino>/<semestre>/` and writes `_manifest_sigaa.json` (title, topic, sha256). Never overwrites a different file with the same name. |
| `listar_disciplinas_ofertadas(curso, turno=None, ano=None, periodo=None)` | Read-only | Searches offered classes by course or institute and flags conflicts against your enrolled timetable. |
| `trocar_imagem_perfil(drive_file_id=None, caminho_ou_url=None, descricao=None, dry_run=False)` | Write | Updates (or simulates when `dry_run=True`) your SIGAA profile picture and description, reading confirmation fields in RAM only. |
| `reiniciar_sessao()` | Idempotent | Restarts the Playwright browser context, clears cached responses, and re-validates the active session. |
| `encerrar_sessao()` | Destructive | Logs out of SIGAA, wipes credentials from RAM, deletes `.sigaa_state/storage_state.json`, and clears the cache. |

Reading tools add `nao_lido` (turma, section, reason) when something could not be read. Such answers are never kept in the 3-minute response cache; a section that a turma does not offer is not a failure.

## 3 Academic Prompts

- `planejar_matricula_semestre(curso, turno_preferido="")` — Cross-references pending mandatory courses from your transcript with conflict-free offered classes.
- `briefing_semana_academica()` — Summarizes upcoming tasks, professor announcements, and attendance counts ordered by deadline.
- `auditar_integralizacao_curricular()` — Reviews completed vs. required credit hours and remaining graduation requirements.

## 4 MCP Resources

- `resource://status-init` — Current authentication state, active vínculo, persistence mode, and Google Drive status.
- `resource://drive-images` — Lists image files inside the optional Google Drive folder.
- `resource://downloads` — Lists generated PDFs and CSVs inside `./downloads`.
- `resource://downloads/{filename}` — Reads a generated CSV (UTF-8 text) or PDF (base64 + metadata) with path-traversal protection.

## UFPA Schedule Code Reference

UFPA formats class schedules as `<Weekdays><Shift><Slots>`, such as `24M56` (Monday & Wednesday, Morning slots 5 and 6 -> `11:10–12:50`):

- **Weekdays:** `2` = Mon, `3` = Tue, `4` = Wed, `5` = Thu, `6` = Fri, `7` = Sat
- **Morning (`M`):** `1` (07:30–08:20), `2` (08:20–09:10), `3` (09:20–10:10), `4` (10:10–11:00), `5` (11:10–12:00), `6` (12:00–12:50)
- **Afternoon (`T`):** `1` (13:00–13:50), `2` (13:50–14:40), `3` (14:50–15:40), `4` (15:40–16:30), `5` (16:40–17:30), `6` (17:30–18:20)
- **Evening (`N`):** `1` (18:30–19:20), `2` (19:20–20:10), `3` (20:10–21:00), `4` (21:00–21:50)
