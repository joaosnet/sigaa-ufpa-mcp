"""Model-facing FastMCP 4.1 tools with Safety Annotations, Dual UI+JSON ToolResult, and Login Auto-Card."""

from __future__ import annotations

from typing import Optional

from fastmcp import FastMCP
from fastmcp.dependencies import CurrentContext
from fastmcp.server.context import Context
from fastmcp.tools import ToolResult
from loguru import logger
from mcp.types import TextContent, ToolAnnotations

from sigaa_mcp.apps.auth_app import (
    AUTH_APP_NAME,
    autenticar_credenciais_ui,
    build_login_required_tool_result,
    encerrar_sessao_ui,
    selecionar_vinculo_ui,
)
from sigaa_mcp.auth import logout_sigaa, restart_sigaa_session
from sigaa_mcp.flows.academico import (
    baixar_historico_escolar_flow,
    consultar_notas_frequencia_flow,
    emitir_atestado_matricula_flow,
)
from sigaa_mcp.flows.frequencia import (
    anexar_frequencia_ao_boletim,
    comparar_disciplina_semestres_flow,
    consultar_frequencia_turmas_flow,
)
from sigaa_mcp.flows.perfil import trocar_imagem_perfil_flow
from sigaa_mcp.flows.turma_virtual import (
    baixar_arquivos_turmas_flow,
    ler_turmas_virtuais_flow,
    listar_participantes_turmas_flow,
)
from sigaa_mcp.flows.turmas import (
    exportar_horarios_csv_flow,
    listar_atividades_pendentes_flow,
    listar_avisos_turmas_flow,
    listar_disciplinas_ofertadas_flow,
)
from sigaa_mcp.schemas import SecaoNaoLida
from sigaa_mcp.semestre import Leitura, escolher_semestre
from sigaa_mcp.session import AuthenticationRequiredError
from sigaa_mcp.ui_components import (
    build_atestado_prefab_app,
    build_atividades_prefab_app,
    build_auth_prefab_app,
    build_avisos_prefab_app,
    build_dual_tool_result,
    build_historico_prefab_app,
    build_horarios_prefab_app,
    build_notas_prefab_app,
    build_ofertadas_prefab_app,
    build_perfil_result_prefab_app,
    serialize_summary_json,
)


def register_tools(mcp: FastMCP) -> None:
    """Register the model-facing SIGAA UFPA tools on the FastMCP server."""

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"academico", "documentos"},
        annotations=ToolAnnotations(
            title="Baixar Histórico Escolar (PDF + Resumo)",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=90.0,
    )
    async def baixar_historico_escolar(
        enviar_drive: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Gera e baixa o PDF oficial do Histórico Escolar no SIGAA UFPA, extraindo CRG, MC, IEA, carga horária e disciplinas pendentes."""
        try:
            resumo = await baixar_historico_escolar_flow(enviar_drive=enviar_drive, ctx=ctx)
            return build_dual_tool_result(resumo, build_historico_prefab_app(resumo))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"academico", "documentos"},
        annotations=ToolAnnotations(
            title="Emitir Atestado de Matrícula (PDF + Grade)",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=90.0,
    )
    async def emitir_atestado_matricula(
        enviar_drive: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Emite o Atestado de Matrícula oficial do período vigente (ou suplementar) em PDF, retornando código de verificação e turmas."""
        try:
            resumo = await emitir_atestado_matricula_flow(enviar_drive=enviar_drive, ctx=ctx)
            return build_dual_tool_result(resumo, build_atestado_prefab_app(resumo))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"academico", "notas"},
        annotations=ToolAnnotations(
            title="Consultar Notas e Frequência",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=150.0,
    )
    async def consultar_notas_frequencia(
        semestre: Optional[str] = None,
        incluir_frequencia_turma: bool = True,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Consulta o boletim oficial 'Minhas Notas' (conceitos E, B, R, I, S, avaliações, faltas e situação).

        Padrão: só o semestre atual. `semestre`: AAAA.P (ex.: 2026.4) ou 'todos' para o histórico.

        ATENÇÃO às duas fontes de faltas: o campo `faltas` vem do BOLETIM (total consolidado, pode estar
        defasado durante o semestre). Com `incluir_frequencia_turma=True`, as disciplinas do semestre
        consultado (com 'todos', só as do mais recente) recebem `frequencia_turma`, lida do Mapa de
        Frequências da turma virtual — a fonte MAIS ATUALIZADA, com presenças, faltas, limite de faltas
        (25% da CH) e faltas restantes. Sempre que `frequencia_turma` existir, use-a para responder sobre
        faltas atuais. O registro aula a aula está em `consultar_frequencia_turmas`.
        """
        leitura = Leitura()
        try:
            todas = await consultar_notas_frequencia_flow(ctx=ctx)
            escolha = escolher_semestre(semestre, [n.semestre for n in todas])
            notas = [n for n in todas if escolha.aceita(n.semestre)]
            semestre_freq = escolher_semestre(None, [n.semestre for n in notas]).usado
            if incluir_frequencia_turma and semestre_freq:
                try:
                    freqs = await consultar_frequencia_turmas_flow(semestre=semestre_freq, ctx=ctx, leitura=leitura)
                    anexar_frequencia_ao_boletim(notas, freqs)
                except AuthenticationRequiredError:
                    raise
                except Exception as exc:  # boletim still useful without live attendance
                    logger.warning(f"Frequência das turmas virtuais indisponível: {exc}")
                    leitura.nao_lido.append(SecaoNaoLida(turma="todas", secao="frequencia", motivo=str(exc)[:160]))
            payload = {**Leitura(escolha, leitura.nao_lido).resumo(), "total_disciplinas": len(notas)}
            if notas:
                payload["fontes_de_faltas"] = {
                    "faltas": "Boletim 'Minhas Notas' (consolidado; pode estar defasado).",
                    "frequencia_turma": (
                        f"Mapa de Frequências da turma virtual (mais atualizado), anexado ao semestre {semestre_freq}."
                        if any(n.frequencia_turma for n in notas)
                        else "Não anexado nesta consulta."
                    ),
                }
                payload["disciplinas"] = [
                    n.model_dump(mode="json", exclude_none=True, exclude={"frequencia_turma": {"registros"}})
                    for n in notas
                ]
            return build_dual_tool_result(
                payload, build_notas_prefab_app(notas, None if escolha.todos else escolha.usado)
            )
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"turmas", "ava"},
        annotations=ToolAnnotations(
            title="Listar Atividades, Questionários e Avaliações",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=180.0,
    )
    async def listar_atividades_pendentes(
        incluir_concluidas: bool = False,
        semestre: Optional[str] = None,
        disciplina: Optional[str] = None,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Lista tarefas, questionários e avaliações do Portal do Discente e das turmas virtuais (AVA).

        As turmas vêm de 'Todas as Turmas Virtuais' (padrão: semestre mais recente), então funciona mesmo
        quando o portal mostra "Nenhuma turma neste semestre". `semestre` no formato AAAA.P ou 'todos'.
        """
        leitura = Leitura()
        try:
            atividades = await listar_atividades_pendentes_flow(
                incluir_concluidas=incluir_concluidas,
                semestre=semestre,
                disciplina_filtro=disciplina,
                ctx=ctx,
                leitura=leitura,
            )
            payload = {
                **leitura.resumo(),
                "incluir_concluidas": incluir_concluidas,
                "total_atividades": len(atividades),
                "atividades": [a.model_dump(mode="json") for a in atividades],
            }
            if not atividades and leitura.completa:
                payload["observacao"] = (
                    "Nenhuma tarefa, questionário ou avaliação pendente no painel do portal nem nas seções "
                    "Tarefas/Questionários/Avaliações das turmas virtuais consultadas. Datas de provas também "
                    "costumam aparecer em notícias e tópicos de aula: use `ler_turma_virtual` para conferir."
                )
            return build_dual_tool_result(payload, build_atividades_prefab_app(atividades, leitura.completa))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"turmas", "horarios"},
        annotations=ToolAnnotations(
            title="Exportar Grade Horária Semanal (CSV)",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=60.0,
    )
    async def exportar_horarios_csv(
        enviar_drive: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Decodifica os códigos de horário da UFPA (ex.: 24M56) em dias e faixas de 50 min, detecta choques e exporta arquivo CSV UTF-8."""
        try:
            resumo = await exportar_horarios_csv_flow(enviar_drive=enviar_drive, ctx=ctx)
            return build_dual_tool_result(resumo, build_horarios_prefab_app(resumo))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"turmas", "ava"},
        annotations=ToolAnnotations(
            title="Listar Avisos e Notícias das Turmas",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=180.0,
    )
    async def listar_avisos_turmas(
        disciplina_filtro: Optional[str] = None,
        limite_por_turma: int = 5,
        semestre: Optional[str] = None,
        ler_texto: bool = True,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Busca notícias publicadas pelos professores no Portal do Discente e nas turmas virtuais (AVA), com o texto completo.

        As turmas vêm de 'Todas as Turmas Virtuais' (padrão: semestre mais recente), então funciona mesmo
        quando o portal mostra "Nenhuma turma neste semestre". `semestre` no formato AAAA.P ou 'todos';
        `ler_texto=False` traz só título e data (mais rápido).
        """
        leitura = Leitura()
        try:
            avisos = await listar_avisos_turmas_flow(
                disciplina_filtro=disciplina_filtro,
                limite_por_turma=limite_por_turma,
                semestre=semestre,
                ler_texto=ler_texto,
                ctx=ctx,
                leitura=leitura,
            )
            payload = {
                **leitura.resumo(),
                "disciplina_filtro": disciplina_filtro or "TODAS",
                "total_avisos": len(avisos),
                "avisos": [a.model_dump(mode="json") for a in avisos],
            }
            return build_dual_tool_result(payload, build_avisos_prefab_app(avisos))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        output_schema=None,
        tags={"turmas", "ava"},
        annotations=ToolAnnotations(
            title="Ler Conteúdo da Turma Virtual",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=240.0,
    )
    async def ler_turma_virtual(
        disciplina: Optional[str] = None,
        semestre: Optional[str] = None,
        secoes: Optional[list[str]] = None,
        limite_noticias: int = 5,
        ler_texto_noticias: bool = True,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Lê o conteúdo das turmas virtuais (AVA): tópicos de aula com materiais, notícias (texto completo),
        arquivos, referências, avaliações, tarefas e questionários. Padrão: semestre atual; 'todos' traz o histórico.

        `disciplina`: nome ou código (ex.: 'Sinais e Sistemas', 'EC01020'); sem ela, lê todas as turmas do semestre.
        `semestre`: AAAA.P (ex.: '2026.4') ou 'todos'; sem ele, usa o semestre mais recente das turmas encontradas.
        `secoes`: subconjunto de ["topicos", "noticias", "arquivos", "referencias", "avaliacoes", "tarefas",
        "questionarios", "participantes"] (padrão: todas, menos participantes). Também traz a 'Última Notícia'
        exibida na página da turma.
        """
        try:
            conteudos = await ler_turmas_virtuais_flow(
                disciplina=disciplina,
                semestre=semestre,
                secoes=secoes,
                limite_noticias=limite_noticias,
                ler_texto_noticias=ler_texto_noticias,
                ctx=ctx,
                leitura=(leitura := Leitura()),
            )
            payload = {
                "disciplina": disciplina or "TODAS",
                **leitura.resumo(),
                "total_turmas": len(conteudos),
                "turmas": [c.model_dump(mode="json", exclude_none=True, exclude={"nao_lido"}) for c in conteudos],
            }
            return ToolResult(content=[TextContent(type="text", text=serialize_summary_json(payload))])
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        output_schema=None,
        tags={"turmas", "ava", "participantes"},
        annotations=ToolAnnotations(
            title="Listar Participantes das Turmas Virtuais",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=600.0,
    )
    async def listar_participantes_turmas(
        disciplina: Optional[str] = None,
        semestre: Optional[str] = None,
        papel: Optional[str] = None,
        incluir_por_turma: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Lista os participantes das turmas virtuais (colegas, docentes e monitores), sem repetir quem está em várias.

        `disciplina`: nome ou código (ex.: 'Sinais e Sistemas', 'EC01020'); sem ela, lê todas as turmas do semestre.
        `semestre`: AAAA.P (ex.: '2026.4') ou 'todos', que varre o histórico; sem ele, usa o mais recente.
        `papel`: 'discente', 'docente' ou 'monitor'; sem ele, traz todos.
        `incluir_por_turma`: traz também a lista de cada turma.
        """
        try:
            payload = await listar_participantes_turmas_flow(
                disciplina=disciplina,
                semestre=semestre,
                papel=papel,
                incluir_por_turma=incluir_por_turma,
                ctx=ctx,
            )
            return ToolResult(content=[TextContent(type="text", text=serialize_summary_json(payload))])
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        output_schema=None,
        tags={"turmas", "ava", "download"},
        annotations=ToolAnnotations(
            title="Baixar Arquivos da Turma Virtual",
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=900.0,
    )
    async def baixar_arquivos_turma(
        disciplina: Optional[str] = None,
        semestre: Optional[str] = None,
        destino: Optional[str] = None,
        filtro_titulo: Optional[str] = None,
        sobrescrever: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Baixa os arquivos publicados na seção 'Arquivos' das turmas virtuais (AVA) com o nome original.

        `disciplina`: nome ou código (ex.: 'Sinais e Sistemas', 'EC01020'). `semestre`: AAAA.P ou 'todos'
        (padrão: o mais recente). `destino`: pasta local; cada semestre vai para `<destino>/<semestre>/`
        (padrão: `DOWNLOAD_PATH/turmas/<disciplina>/<semestre>/`). `filtro_titulo` restringe por título,
        descrição ou tópico. Arquivos já existentes e idênticos são mantidos; um arquivo diferente com o
        mesmo nome ganha sufixo ' (2)' a menos que `sobrescrever=True`. Grava `_manifest_sigaa.json`
        (título, tópico, sha256) em cada pasta.
        """
        try:
            baixados = await baixar_arquivos_turmas_flow(
                disciplina=disciplina,
                semestre=semestre,
                destino=destino,
                filtro_titulo=filtro_titulo,
                sobrescrever=sobrescrever,
                ctx=ctx,
            )
            contagem: dict[str, int] = {}
            for b in baixados:
                contagem[b.status] = contagem.get(b.status, 0) + 1
            payload = {
                "disciplina": disciplina or "TODAS",
                "semestre": semestre or "mais recente",
                "total": len(baixados),
                "por_status": contagem,
                "arquivos": [b.model_dump(mode="json", exclude_defaults=True) for b in baixados],
            }
            return ToolResult(content=[TextContent(type="text", text=serialize_summary_json(payload))])
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        output_schema=None,
        tags={"academico", "frequencia"},
        annotations=ToolAnnotations(
            title="Consultar Frequência Atualizada das Turmas",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=600.0,
    )
    async def consultar_frequencia_turmas(
        disciplina: Optional[str] = None,
        semestre: Optional[str] = None,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Lê o Mapa de Frequências de cada turma virtual — a fonte MAIS ATUALIZADA de faltas (o boletim pode estar defasado).

        Retorna presenças, aulas ministradas, faltas, % de frequência, limite de faltas (25% das aulas da CH),
        faltas restantes, alerta de risco e o registro aula a aula. `disciplina` aceita nome ou código.
        Padrão: só o semestre atual. `semestre`: AAAA.P (ex.: 2026.2) ou 'todos' para o histórico (demora
        cerca de 5 segundos por turma).
        """
        leitura = Leitura()
        try:
            freqs = await consultar_frequencia_turmas_flow(
                disciplina_filtro=disciplina, semestre=semestre, ctx=ctx, leitura=leitura
            )
            payload = {
                "fonte": "Mapa de Frequências da turma virtual (SIGAA AVA)",
                **leitura.resumo(),
                "total_turmas": len(freqs),
                "turmas_em_risco": [f.disciplina for f in freqs if f.em_risco],
                # Without a reading the counters are only defaults: zeros that would pass for real ones.
                "turmas": [f.model_dump(mode="json", exclude_defaults=bool(f.erro)) for f in freqs],
            }
            return ToolResult(content=[TextContent(type="text", text=serialize_summary_json(payload))])
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        output_schema=None,
        tags={"turmas", "oferta", "comparativo"},
        annotations=ToolAnnotations(
            title="Comparar Disciplina entre Semestres",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=240.0,
    )
    async def comparar_disciplina_semestres(
        disciplina: str,
        semestres: Optional[list[str]] = None,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Compara uma mesma disciplina (nome ou código, ex.: 'Cálculo I' ou 'NITAE005') em vários semestres, cursados ou não.

        Para cada semestre: turmas ofertadas pela UFPA (docentes, horários, local, vagas ofertadas/ocupadas,
        taxa de ocupação) e, se você cursou, seu resultado no boletim (conceito, faltas, situação).
        `semestres` no formato AAAA.P (ex.: ["2024.4", "2025.2"]); se omitido, usa os semestres em que
        você cursou a disciplina + os 4 semestres mais recentes do seu boletim.
        """
        try:
            comp = await comparar_disciplina_semestres_flow(
                disciplina=disciplina, semestres=semestres, ctx=ctx
            )
            return ToolResult(
                content=[TextContent(type="text", text=serialize_summary_json(comp.model_dump(mode="json")))]
            )
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"turmas", "oferta"},
        annotations=ToolAnnotations(
            title="Listar Disciplinas Ofertadas e Conflitos",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=75.0,
    )
    async def listar_disciplinas_ofertadas(
        curso: str,
        turno: Optional[str] = None,
        ano: Optional[int] = None,
        periodo: Optional[int] = None,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Pesquisa disciplinas e turmas ofertadas por curso ou instituto na UFPA, apontando automaticamente choques de horário com sua grade."""
        ofertadas = await listar_disciplinas_ofertadas_flow(
            curso_ou_unidade=curso,
            turno=turno,
            ano=ano,
            periodo=periodo,
            ctx=ctx,
        )
        payload = {
            "curso": curso,
            "turno": turno or "TODOS",
            "total_turmas": len(ofertadas),
            "turmas_sem_choque": sum(1 for o in ofertadas if not o.tem_choque_com_grade),
            "turmas": [o.model_dump(mode="json") for o in ofertadas],
        }
        return build_dual_tool_result(payload, build_ofertadas_prefab_app(ofertadas, curso))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"perfil", "escrita"},
        annotations=ToolAnnotations(
            title="Trocar Foto e Descrição de Perfil no SIGAA",
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
        timeout=75.0,
    )
    async def trocar_imagem_perfil(
        drive_file_id: Optional[str] = None,
        caminho_ou_url: Optional[str] = None,
        descricao: Optional[str] = None,
        dry_run: bool = False,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Atualiza (ou simula com dry_run=True) a foto e descrição do perfil discente via arquivo local, URL HTTPS, data URI ou Google Drive."""
        try:
            res = await trocar_imagem_perfil_flow(
                drive_file_id=drive_file_id,
                caminho_ou_url=caminho_ou_url,
                descricao=descricao,
                dry_run=dry_run,
                ctx=ctx,
            )
            return build_dual_tool_result(res, build_perfil_result_prefab_app(res))
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"sessao"},
        annotations=ToolAnnotations(
            title="Reiniciar Sessão do Navegador SIGAA",
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=60.0,
    )
    async def reiniciar_sessao() -> ToolResult:
        """Reinicia o contexto Chromium do Playwright, invalida o cache temporário e reautentica a sessão ativa se disponível."""
        estado = await restart_sigaa_session()
        prefab = build_auth_prefab_app(
            estado=estado,
            login_tool_ref=autenticar_credenciais_ui,
            vinculo_tool_ref=selecionar_vinculo_ui,
            logout_tool_ref=encerrar_sessao_ui,
        )
        return build_dual_tool_result(estado, prefab, fastmcp_app_name=AUTH_APP_NAME)

    @mcp.tool(
        app=True,
        output_schema=None,
        tags={"sessao"},
        annotations=ToolAnnotations(
            title="Encerrar Sessão / Logout Seguro do SIGAA",
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=45.0,
    )
    async def encerrar_sessao() -> ToolResult:
        """Faz logoff no SIGAA UFPA, apaga credenciais da memória RAM, remove storage_state.json salvo e invalida todo o cache."""
        estado = await logout_sigaa()
        prefab = build_auth_prefab_app(
            estado=estado,
            login_tool_ref=autenticar_credenciais_ui,
            vinculo_tool_ref=selecionar_vinculo_ui,
            logout_tool_ref=encerrar_sessao_ui,
        )
        return build_dual_tool_result(estado, prefab, fastmcp_app_name=AUTH_APP_NAME)
