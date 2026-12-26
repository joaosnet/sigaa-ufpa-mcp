# Documentação Técnica — SIGAA UFPA MCP

[← Voltar ao README](../README.pt-BR.md) · [English](README.md) · [Español](es.md)

## Arquitetura Determinística (Zero Tokens Externos)

O servidor navega no [SIGAA da UFPA](https://sigaa.ufpa.br) usando seletores determinísticos do Playwright, submissão direta de formulários JSF (`_cmItemList`), parsers HTML `BeautifulSoup4`/`lxml` e extração de PDF com `pypdf` 7. Nenhuma chave de API de LLM externa é usada.

```mermaid
flowchart TD
    Client["Cliente MCP (Antigravity · Claude · Cursor · Navegador)"] -->|"HTTP :8003/mcp · stdio · /login"| MW["Middlewares FastMCP 4.1\nErrorHandling · Timing · AppOnlyVisibility · ResponseCaching · ResponseLimiting"]
    MW --> AuthApp["AutenticacaoSigaaApp + Rota /login\nSenha Mascarada (App-Only) · Vínculos · Logout"]
    MW --> Apps["FastMCP Apps (Prefab UI)\nPainel Acadêmico · Explorador de Turmas · Estúdio de Perfil"]
    MW --> Tools["10 Tools com Retorno Dual (@mcp.tool app=True)\nJSON p/ IA + Prefab UI p/ Host"]
    MW --> Meta["3 Prompts Acadêmicos · 4 Resources MCP"]
    AuthApp -->|"Direto p/ RAM Volátil"| Session["SigaaSessionManager\nPlaywright Chromium + asyncio.Lock + Cookies Opcionais"]
    Apps --> Flows["Fluxos Determinísticos\nacademico.py · turmas.py · perfil.py"]
    Tools --> Flows
    Flows --> Session
    Flows --> Parsers["Parsers\nBS4/lxml · pypdf 7 · Motor de Horários e Conflitos UFPA"]
    Flows -.->|"OAuth 2.0 Opcional"| Drive["Google Drive v3"]
    Session --> VNC["Docker Xvfb :99 + noVNC :6080"]
```

### Segurança do Login Visual

- **Isolamento da Senha (`visibility=["app"]`):** O campo `input_type="password"` em `abrir_login_sigaa` chama `autenticar_credenciais_ui` (`model=False`), filtrado por `AppOnlyVisibilityMiddleware`. A senha vai direto da interface para a RAM do servidor Python e nunca entra no chat ou no contexto do LLM.
- **Portal Local (`/login`):** Disponível em `http://localhost:8003/login` com proteção CSRF (`HttpOnly`, `SameSite=Strict`), tema claro/escuro automático, seleção de múltiplos vínculos e botão de logout.
- **Persistência Opcional por Cookies:** A opção *"Manter sessão ativa"* grava apenas cookies de navegador em `.sigaa_state/storage_state.json` (`0600`), sem salvar senhas em disco.

---

## 4 Aplicativos Interativos (`FastMCPApp`)

| Aplicativo | Tool de Entrada | Função |
| :--- | :--- | :--- |
| `AutenticacaoSigaaApp` | `abrir_login_sigaa` | Login com senha mascarada, escolha de vínculo, opção de manter sessão por cookies e logout. Retornado automaticamente se qualquer tool for chamada sem sessão ativa. |
| `PainelAcademicoApp` | `abrir_painel_academico` | Abas com índices (`CRG`, `MC`, `IEA`), turmas do semestre, boletim filtrável de notas/faltas, avisos e emissão em 1 clique de Histórico e Atestado em PDF. |
| `ExploradorTurmasApp` | `abrir_explorador_turmas` | Busca de ofertas por curso e turno (`M`/`T`/`N`) com detecção automática de choque de horário contra sua grade atual e exportação CSV. |
| `PerfilDiscenteApp` | `abrir_estudio_perfil` | Validação, simulação segura (`dry_run=True`) ou troca da foto (arquivo local, URL HTTPS ou Google Drive) e descrição pessoal. |

---

## 10 Tools, 3 Prompts e 4 Resources

As tools com tela retornam `ToolResult` dual: JSON UTF-8 estruturado em `content[0].text` para o modelo e interface `Prefab` em `structured_content`.

| Tool | Segurança | Descrição |
| :--- | :---: | :--- |
| `consultar_novidades(semestre=None, desde=None, idade_maxima_min=60, incluir_diploma=True)` | Leitura | Comece por ela. Lê o semestre mais recente (ou `semestre`) numa passada e devolve só o que mudou: notas, conceitos, faltas, frequência, avisos com o texto, arquivos, tarefas, questionários, avaliações, turmas novas e diploma, mais as pendências em aberto. `desde` escolhe o início (padrão: últimos 7 dias, máximo 30); a primeira leitura guarda o estado e devolve as contagens. Responde sem abrir o SIGAA enquanto a última leitura completa tiver menos de `idade_maxima_min` minutos (`0` lê de novo). O estado, com notas e avisos, fica em `.sigaa_state/novidades.json`, mesmo depois de `encerrar_sessao`. Só JSON, sem tela. |
| `baixar_historico_escolar(enviar_drive=False)` | Leitura | Baixa o PDF oficial do Histórico Escolar e extrai `CRG`, `MC`, `IEA`, carga horária e obrigatórias pendentes. |
| `emitir_atestado_matricula(enviar_drive=False)` | Leitura | Emite o Atestado de Matrícula (com fallback para Período Suplementar), salva PDF via CDP e extrai turmas + código de verificação. |
| `consultar_diploma()` | Leitura | Andamento do diploma: pedidos de validação de documentos (data, status e documentos), se a lista *Alunos Aptos a Colar Grau* foi publicada e o que diz a sua linha, e se há diploma digital. Nunca cria nem cancela pedido, nem mostra dados de outros alunos. Só JSON, sem tela. |
| `consultar_notas_frequencia(semestre=None, incluir_frequencia_turma=True)` | Leitura | Extrai conceitos UFPA (`E`, `B`, `R`, `I`, `S`), avaliações parciais, faltas e situação do semestre mais recente (padrão), de `semestre` ou de todos (`'todos'`). `faltas` é o total consolidado do **boletim**; as disciplinas do semestre consultado (com `'todos'`, só do mais recente) recebem `frequencia_turma`, a contagem atualizada da turma virtual, sem o registro aula a aula. |
| `consultar_frequencia_turmas(disciplina=None, semestre=None)` | Leitura | Lê o *Mapa de Frequências* de cada turma virtual (fonte mais atualizada): presenças, aulas ministradas, faltas, % de frequência, limite de faltas (25% da CH), faltas restantes, alerta de risco e registro aula a aula. Padrão: semestre mais recente, ou `semestre`/`'todos'`. |
| `comparar_disciplina_semestres(disciplina, semestres=None)` | Leitura | Compara uma disciplina (nome ou código) em vários semestres, cursados ou não: turmas ofertadas, docentes, horários, vagas e ocupação, além do seu resultado no boletim quando cursou. |
| `listar_atividades_pendentes(incluir_concluidas=False, semestre=None, disciplina=None)` | Leitura | Varre o Portal do Discente e cada turma virtual (*AVA*, via *Todas as Turmas Virtuais*) buscando tarefas, questionários e avaliações. Um resultado vazio traz `observacao` dizendo que não há pendências, só quando todas as seções foram lidas. |
| `exportar_horarios_csv(enviar_drive=False)` | Leitura | Decodifica horários UFPA em faixas de 50 min, checa conflitos e gera CSV UTF-8 em `./downloads`. |
| `listar_avisos_turmas(disciplina_filtro=None, limite_por_turma=5, semestre=None, ler_texto=True)` | Leitura | Coleta as notícias do portal e da seção Notícias de cada turma virtual (*AVA*), com o texto completo. As turmas vêm de *Todas as Turmas Virtuais* (padrão: semestre mais recente, ou `semestre`/`'todos'`), então funciona mesmo quando o portal não mostra turmas no semestre. |
| `ler_turma_virtual(disciplina=None, semestre=None, secoes=None, limite_noticias=5, ler_texto_noticias=True)` | Leitura | Lê a turma virtual (padrão: semestre mais recente, ou `semestre`/`'todos'`): tópicos de aula com materiais, notícias (texto completo), arquivos, referências, avaliações, tarefas e questionários, além da caixa *Última Notícia*. `secoes` escolhe um subconjunto. |
| `listar_participantes_turmas(disciplina=None, semestre=None, papel=None, incluir_por_turma=False)` | Leitura | Lista as pessoas das suas turmas virtuais (colegas, docentes e monitores) sem repetir quem está em mais de uma, e mostra as turmas em comum com cada uma. Padrão: semestre mais recente, ou `semestre`/`'todos'`. `papel` filtra `discente`, `docente` ou `monitor`; `incluir_por_turma` traz também a lista de cada turma. Só JSON, sem tela. São dados pessoais de outras pessoas: não publique a resposta. |
| `baixar_arquivos_turma(disciplina=None, semestre=None, destino=None, filtro_titulo=None, sobrescrever=False)` | Escrita local | Baixa os arquivos da seção *Arquivos* da turma virtual com o nome original, em `<destino>/<semestre>/`, e grava `_manifest_sigaa.json` (título, tópico, sha256). Não sobrescreve arquivos diferentes com o mesmo nome. |
| `listar_disciplinas_ofertadas(curso, turno=None, ano=None, periodo=None)` | Leitura | Pesquisa turmas ofertadas na UFPA e aponta choques com sua grade atual. |
| `trocar_imagem_perfil(drive_file_id=None, caminho_ou_url=None, descricao=None, dry_run=False)` | Escrita | Atualiza (ou simula com `dry_run=True`) foto e descrição do perfil lendo campos de confirmação apenas em RAM. |
| `reiniciar_sessao()` | Idempotente | Reinicia o contexto Chromium, limpa o cache temporário e revalida a sessão. |
| `encerrar_sessao()` | Destrutiva | Faz logoff no SIGAA, apaga credenciais da RAM, remove `.sigaa_state/storage_state.json` e limpa o cache. |

As tools de leitura acrescentam `nao_lido` (turma, seção, motivo) quando algo não pôde ser lido. Essas respostas nunca ficam no cache de 3 minutos; seção que a turma não oferece não é falha.

### Prompts Acadêmicos
- `planejar_matricula_semestre(curso, turno_preferido="")` — Cruza obrigatórias pendentes do histórico com turmas ofertadas sem choque.
- `briefing_semana_academica()` — Resume pendências, avisos docentes e faltas por prioridade de prazo.
- `auditar_integralizacao_curricular()` — Analisa carga horária cumprida vs. exigida e requisitos restantes para colação.

### Resources MCP
- `resource://status-init` — Estado da autenticação, vínculo ativo, persistência e status do Drive.
- `resource://drive-images` — Lista imagens na pasta opcional do Google Drive.
- `resource://downloads` — Lista PDFs e CSVs gerados em `./downloads`.
- `resource://downloads/{filename}` — Lê CSV (UTF-8) ou PDF (base64 + metadados) com proteção contra *path traversal*.

---

## Códigos de Horário da UFPA

Formato `<Dias><Turno><Blocos>` (ex.: `24M56` = Segunda e Quarta, Manhã, blocos 5 e 6 -> `11:10–12:50`):

- **Dias:** `2` Seg · `3` Ter · `4` Qua · `5` Qui · `6` Sex · `7` Sáb
- **Manhã (`M`):** `1` 07:30–08:20 · `2` 08:20–09:10 · `3` 09:20–10:10 · `4` 10:10–11:00 · `5` 11:10–12:00 · `6` 12:00–12:50
- **Tarde (`T`):** `1` 13:00–13:50 · `2` 13:50–14:40 · `3` 14:50–15:40 · `4` 15:40–16:30 · `5` 16:40–17:30 · `6` 17:30–18:20
- **Noite (`N`):** `1` 18:30–19:20 · `2` 19:20–20:10 · `3` 20:10–21:00 · `4` 21:00–21:50

---

## Variáveis Opcionais (`.env`) e Testes

Crie um arquivo `.env` na raiz do repositório, com um `CHAVE=valor` por linha (sem aspas), apenas se desejar login automático desassistido, upload para Google Drive ou mudar um padrão abaixo. O trecho do proxy sob demanda no README passa esse arquivo para `docker run --env-file`, que se recusa a iniciar quando ele não existe; nesse caso o arquivo é necessário mesmo vazio (`touch .env`):

| Variável | Padrão | Descrição |
| :--- | :--- | :--- |
| `SIGAA_USERNAME` / `SIGAA_PASSWORD` | *(vazios)* | Credenciais opcionais (deixe vazias para usar o Login Visual) |
| `SIGAA_MATRICULA` | *(vazio)* | Matrícula preferencial quando houver múltiplos vínculos |
| `MCP_TRANSPORT` | `stdio` | `stdio` (clientes locais) ou `http` (Docker / URL) |
| `MCP_SERVER_PORT` | `8003` | Porta HTTP para `/mcp`, `/login` e `/health` |
| `CHROME_HEADLESS` | `true` (`false` no Docker) | Execução sem janela localmente ou visível via noVNC no Docker |
| `VNC_PASSWORD` | `sigaa` | Senha do noVNC (`:6080`) e x11vnc (`:5900`) no Docker |
| `DRIVE_FOLDER_ID` | *(vazio)* | ID opcional da pasta no Google Drive |

Para rodar a suíte de testes automatizados:

```bash
uv run pytest -v
```
