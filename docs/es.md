# Documentación Técnica — SIGAA UFPA MCP

[← Volver al README](../README.es.md) · [English](README.md) · [Português](pt-BR.md)

## Arquitectura Determinista (Cero Tokens Externos)

El servidor interactúa con el [portal SIGAA de la UFPA](https://sigaa.ufpa.br) mediante selectores deterministas de Playwright, envío directo de formularios JSF (`_cmItemList`), analizadores HTML `BeautifulSoup4`/`lxml` y extracción de PDF con `pypdf` 7. No requiere claves de API de LLM externas.

```mermaid
flowchart TD
    Client["Cliente MCP (Antigravity · Claude · Cursor · Navegador)"] -->|"HTTP :8003/mcp · stdio · /login"| MW["Middlewares FastMCP 4.1\nErrorHandling · Timing · AppOnlyVisibility · ResponseCaching · ResponseLimiting"]
    MW --> AuthApp["AutenticacaoSigaaApp + Ruta /login\nContraseña Oculta (App-Only) · Vínculos · Logout"]
    MW --> Apps["FastMCP Apps (Prefab UI)\nPanel Académico · Explorador de Cursos · Estudio de Perfil"]
    MW --> Tools["10 Tools de Salida Dual (@mcp.tool app=True)\nJSON para IA + Prefab UI para Host"]
    MW --> Meta["3 Prompts Académicos · 4 Resources MCP"]
    AuthApp -->|"Directo a RAM Volátil"| Session["SigaaSessionManager\nPlaywright Chromium + asyncio.Lock + Cookies Opcionales"]
    Apps --> Flows["Flujos Deterministas\nacademico.py · turmas.py · perfil.py"]
    Tools --> Flows
    Flows --> Session
    Flows --> Parsers["Analizadores\nBS4/lxml · pypdf 7 · Motor de Horarios y Choques UFPA"]
    Flows -.->|"OAuth 2.0 Opcional"| Drive["Google Drive v3"]
    Session --> VNC["Docker Xvfb :99 + noVNC :6080"]
```

### Seguridad del Inicio de Sesión Visual

- **Aislamiento de Contraseña (`visibility=["app"]`):** El campo `input_type="password"` en `abrir_login_sigaa` invoca `autenticar_credenciais_ui` (`model=False`), filtrado por `AppOnlyVisibilityMiddleware`. La contraseña viaja directamente a la RAM volátil de Python sin pasar por el chat ni por el LLM.
- **Portal Local (`/login`):** Disponible en `http://localhost:8003/login` con protección CSRF (`HttpOnly`, `SameSite=Strict`), modo claro/oscuro, selección de múltiples vínculos y cierre de sesión.
- **Persistencia Opcional por Cookies:** La opción *"Mantener sesión activa"* guarda solo cookies en `.sigaa_state/storage_state.json` (`0600`), nunca contraseñas en disco.

---

## 4 Aplicaciones Interactivas (`FastMCPApp`)

| Aplicación | Tool de Entrada | Función |
| :--- | :--- | :--- |
| `AutenticacaoSigaaApp` | `abrir_login_sigaa` | Inicio de sesión con contraseña oculta, selector de vínculos, persistencia opcional de cookies y logout. Se abre automáticamente si se llama una herramienta sin sesión activa. |
| `PainelAcademicoApp` | `abrir_painel_academico` | Panel en pestañas con índices (`CRG`, `MC`, `IEA`), materias actuales, calificaciones/faltas filtrables, avisos y descarga en 1 clic de Historial y Certificado en PDF. |
| `ExploradorTurmasApp` | `abrir_explorador_turmas` | Búsqueda de cursos ofertados por carrera y turno (`M`/`T`/`N`) con detección automática de choques de horario y exportación CSV. |
| `PerfilDiscenteApp` | `abrir_estudio_perfil` | Validación, simulación segura (`dry_run=True`) o cambio de foto (archivo local, URL HTTPS o Google Drive) y descripción personal. |

---

## 10 Herramientas, 3 Prompts y 4 Recursos

Todas las herramientas devuelven `ToolResult` dual: JSON UTF-8 en `content[0].text` para el modelo y vista interactiva `Prefab` en `structured_content`.

| Herramienta | Seguridad | Descripción |
| :--- | :---: | :--- |
| `consultar_novidades(semestre=None, desde=None, idade_maxima_min=60, incluir_diploma=True)` | Lectura | Empieza por ella. Lee el semestre más reciente (o `semestre`) en una sola pasada y devuelve solo lo que cambió: notas, conceptos, faltas, asistencia, noticias con su texto, archivos, tareas, cuestionarios, evaluaciones, turmas nuevas y diploma, además de los pendientes abiertos. `desde` elige el inicio (por defecto, los últimos 7 días; máximo 30); la primera lectura guarda el estado y devuelve los conteos. Responde sin abrir SIGAA mientras la última lectura completa tenga menos de `idade_maxima_min` minutos (`0` vuelve a leer). El estado, con notas y noticias, queda en `.sigaa_state/novidades.json`, incluso después de `encerrar_sessao`. Solo JSON, sin pantalla. |
| `baixar_historico_escolar(enviar_drive=False)` | Lectura | Descarga el PDF oficial del Historial Académico y extrae `CRG`, `MC`, `IEA`, carga horaria y obligatorias pendientes. |
| `emitir_atestado_matricula(enviar_drive=False)` | Lectura | Emite el Certificado de Matrícula (con soporte para período suplementario), guarda PDF vía CDP y extrae materias + código de verificación. |
| `consultar_diploma()` | Lectura | Avance del diploma: solicitudes de validación de documentos (fecha, estado y documentos), si la lista *Alunos Aptos a Colar Grau* fue publicada y qué dice tu fila, y si hay diploma digital. Nunca crea ni cancela solicitudes, ni muestra datos de otros alumnos. Solo JSON, sin pantalla. |
| `consultar_notas_frequencia(semestre=None, incluir_frequencia_turma=True)` | Lectura | Consulta conceptos oficiales UFPA (`E`, `B`, `R`, `I`, `S`), notas parciales, faltas y estado del semestre más reciente (por defecto), de `semestre` o de todos (`'todos'`). `faltas` es el total consolidado del **boletín**; las asignaturas del semestre consultado (con `'todos'`, solo las del más reciente) reciben `frequencia_turma`, el conteo actualizado de la turma virtual, sin el registro por clase. |
| `consultar_frequencia_turmas(disciplina=None, semestre=None)` | Lectura | Lee el *Mapa de Frequências* de cada turma virtual (fuente más actualizada): presencias, clases dictadas, faltas, % de asistencia, límite de faltas (25% de la CH), faltas restantes, alerta de riesgo y registro por clase. Por defecto el semestre más reciente, o `semestre`/`'todos'`. |
| `comparar_disciplina_semestres(disciplina, semestres=None)` | Lectura | Compara una asignatura (nombre o código) en varios semestres, cursados o no: turmas ofertadas, docentes, horarios, cupos y ocupación, además de tu resultado en el boletín cuando la cursaste. |
| `listar_atividades_pendentes(incluir_concluidas=False, semestre=None, disciplina=None)` | Lectura | Revisa el Portal del Estudiante y cada turma virtual (*AVA*, vía *Todas as Turmas Virtuais*) buscando tareas, cuestionarios y evaluaciones. Un resultado vacío trae `observacao` diciendo que no hay pendientes, solo cuando se leyeron todas las secciones. |
| `exportar_horarios_csv(enviar_drive=False)` | Lectura | Decodifica horarios UFPA en bloques de 50 min, verifica solapamientos y guarda CSV UTF-8 en `./downloads`. |
| `listar_avisos_turmas(disciplina_filtro=None, limite_por_turma=5, semestre=None, ler_texto=True)` | Lectura | Recopila las noticias del portal y de la sección Notícias de cada turma virtual (*AVA*), con el texto completo. Las turmas vienen de *Todas as Turmas Virtuais* (por defecto el semestre más reciente, o `semestre`/`'todos'`), así que funciona aunque el portal no muestre turmas en el semestre. |
| `ler_turma_virtual(disciplina=None, semestre=None, secoes=None, limite_noticias=5, ler_texto_noticias=True)` | Lectura | Lee la turma virtual (por defecto el semestre más reciente, o `semestre`/`'todos'`): tópicos de clase con materiales, noticias (texto completo), archivos, referencias, evaluaciones, tareas y cuestionarios, además del recuadro *Última Notícia*. `secoes` elige un subconjunto. |
| `listar_participantes_turmas(disciplina=None, semestre=None, papel=None, incluir_por_turma=False)` | Lectura | Lista las personas de tus turmas virtuales (compañeros, docentes y monitores) sin repetir a quien está en más de una, y muestra las turmas en común con cada una. Por defecto el semestre más reciente, o `semestre`/`'todos'`. `papel` filtra `discente`, `docente` o `monitor`; `incluir_por_turma` añade la lista de cada turma. Solo JSON, sin pantalla. Son datos personales de otras personas: no publiques la respuesta. |
| `baixar_arquivos_turma(disciplina=None, semestre=None, destino=None, filtro_titulo=None, sobrescrever=False)` | Escritura local | Descarga los archivos de la sección *Arquivos* de la turma virtual con su nombre original en `<destino>/<semestre>/` y guarda `_manifest_sigaa.json` (título, tópico, sha256). No sobrescribe archivos distintos con el mismo nombre. |
| `listar_disciplinas_ofertadas(curso, turno=None, ano=None, periodo=None)` | Lectura | Busca materias ofertadas en la UFPA y marca choques con su horario matriculado. |
| `trocar_imagem_perfil(drive_file_id=None, caminho_ou_url=None, descricao=None, dry_run=False)` | Escritura | Actualiza (o simula con `dry_run=True`) foto y biografía leyendo datos de confirmación únicamente en RAM. |
| `reiniciar_sessao()` | Idempotente | Reinicia el contexto de Chromium, limpia la caché y revalida la sesión activa. |
| `encerrar_sessao()` | Destructiva | Cierra sesión en SIGAA, limpia credenciales en RAM, elimina `.sigaa_state/storage_state.json` y purga la caché. |

Las herramientas de lectura añaden `nao_lido` (turma, sección, motivo) cuando algo no pudo leerse. Esas respuestas nunca quedan en la caché de 3 minutos; una sección que la turma no ofrece no es un fallo.

### Prompts Académicos
- `planejar_matricula_semestre(curso, turno_preferido="")` — Cruza obligatorias pendientes con grupos ofertados sin choque de horario.
- `briefing_semana_academica()` — Resume entregas abiertas, avisos docentes y faltas ordenados por fecha límite.
- `auditar_integralizacao_curricular()` — Audita créditos aprobados frente a exigidos y requisitos restantes de graduación.

### Recursos MCP
- `resource://status-init` — Estado de sesión, vínculo activo, persistencia y Google Drive.
- `resource://drive-images` — Lista imágenes disponibles en la carpeta opcional de Google Drive.
- `resource://downloads` — Lista archivos PDF y CSV generados en `./downloads`.
- `resource://downloads/{filename}` — Lee CSV (UTF-8) o PDF (base64 + metadatos) con protección contra *path traversal*.

---

## Códigos de Horario UFPA

Formato `<Días><Turno><Bloques>` (ej.: `24M56` = Lunes y Miércoles, Mañana, bloques 5 y 6 -> `11:10–12:50`):

- **Días:** `2` Lun · `3` Mar · `4` Mié · `5` Jue · `6` Vie · `7` Sáb
- **Mañana (`M`):** `1` 07:30–08:20 · `2` 08:20–09:10 · `3` 09:20–10:10 · `4` 10:10–11:00 · `5` 11:10–12:00 · `6` 12:00–12:50
- **Tarde (`T`):** `1` 13:00–13:50 · `2` 13:50–14:40 · `3` 14:50–15:40 · `4` 15:40–16:30 · `5` 16:40–17:30 · `6` 17:30–18:20
- **Noche (`N`):** `1` 18:30–19:20 · `2` 19:20–20:10 · `3` 20:10–21:00 · `4` 21:00–21:50

---

## Variables Opcionales (`.env`) y Pruebas

Cree un archivo `.env` en la raíz del repositorio, con un `CLAVE=valor` por línea (sin comillas), solo si desea inicio de sesión automático desatendido, integración con Google Drive o cambiar un valor por defecto de abajo. El fragmento del proxy bajo demanda del README pasa ese archivo a `docker run --env-file`, que se niega a iniciar cuando no existe; en ese caso el archivo es necesario aunque esté vacío (`touch .env`):

| Variable | Por defecto | Descripción |
| :--- | :--- | :--- |
| `SIGAA_USERNAME` / `SIGAA_PASSWORD` | *(vacíos)* | Credenciales opcionales (dejar vacías para usar Login Visual) |
| `SIGAA_MATRICULA` | *(vacío)* | Matrícula preferida cuando existen múltiples vínculos |
| `MCP_TRANSPORT` | `stdio` | `stdio` (escritorio) o `http` (Docker / URL) |
| `MCP_SERVER_PORT` | `8003` | Puerto HTTP para `/mcp`, `/login` y `/health` |
| `CHROME_HEADLESS` | `true` (`false` en Docker) | Sin ventana localmente o visible vía noVNC en Docker |
| `VNC_PASSWORD` | `sigaa` | Contraseña de noVNC (`:6080`) y x11vnc (`:5900`) en Docker |
| `DRIVE_FOLDER_ID` | *(vacío)* | ID opcional de carpeta en Google Drive |

Ejecutar pruebas automatizadas:

```bash
uv run pytest -v
```
