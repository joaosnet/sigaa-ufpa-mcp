"""Tools that answer only what matters now: what changed in SIGAA since the last reading."""

from __future__ import annotations

from typing import Optional

from fastmcp import FastMCP
from fastmcp.dependencies import CurrentContext
from fastmcp.server.context import Context
from fastmcp.tools import ToolResult
from mcp.types import TextContent, ToolAnnotations

from sigaa_mcp.apps.auth_app import build_login_required_tool_result
from sigaa_mcp.flows.novidades import consultar_novidades_flow
from sigaa_mcp.session import AuthenticationRequiredError
from sigaa_mcp.ui_components import serialize_summary_json


def register_tools_novidades(mcp: FastMCP) -> None:
    """Register the short-answer tools on the FastMCP instance."""

    # Not in CACHED_READ_TOOLS: it keeps its own state, with the time of the reading.
    @mcp.tool(
        output_schema=None,
        tags={"novidades"},
        annotations=ToolAnnotations(
            title="Novidades do SIGAA",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        timeout=270.0,
    )
    async def consultar_novidades(
        semestre: Optional[str] = None,
        desde: Optional[str] = None,
        idade_maxima_min: int = 60,
        ctx: Context = CurrentContext(),
    ) -> ToolResult:
        """Mostra só o que mudou no SIGAA: notas, conceitos, faltas, frequência, avisos (com texto), arquivos,
        tarefas, questionários, avaliações e disciplinas novas, mais as pendências em aberto. Use antes das outras.

        `semestre`: AAAA.P, um por vez; sem ele, o mais recente.
        `desde`: 'AAAA-MM-DD HH:MM', 'AAAA-MM-DD' ou 'dd/mm/aaaa', hora de Belém; sem ele, os últimos 7 dias
        (máximo 30). Numa rotina, passe o `lido_em` da resposta anterior.
        `idade_maxima_min`: responde da última leitura completa se ela for mais nova que isso; 0 lê de novo.
        `nao_lido` é o que o SIGAA não entregou, não "nada de novo"; `texto_nao_lido`: leia com `ler_turma_virtual`.
        """
        try:
            payload = await consultar_novidades_flow(
                semestre=semestre, desde=desde, idade_maxima_min=idade_maxima_min, ctx=ctx
            )
            return ToolResult(content=[TextContent(type="text", text=serialize_summary_json(payload))])
        except AuthenticationRequiredError as exc:
            return build_login_required_tool_result(str(exc))
