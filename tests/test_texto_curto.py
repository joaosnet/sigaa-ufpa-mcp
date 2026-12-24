"""Short text by default; the Prefab screen tree only for clients that declare the UI extension."""

from __future__ import annotations

import json

from fastmcp import Client
from fastmcp.apps import UI_EXTENSION_ID
from mcp.client.extension import ClientExtension

import sigaa_mcp.tools as tools_mod
from server import invalidate_response_cache, mcp
from sigaa_mcp.schemas import NotaDisciplina
from sigaa_mcp.ui_components import serialize_summary_json


class UiClient(ClientExtension):
    identifier = UI_EXTENSION_ID

    def settings(self) -> dict:
        return {"mimeTypes": ["text/html;profile=mcp-app"]}


def test_short_text_drops_empty_and_internal_fields_but_keeps_zero_and_false() -> None:
    text = serialize_summary_json(
        {
            "faltas": 0,
            "em_risco": False,
            "unidade_1": "0,0",
            "unidade_2": "--",
            "situacao": "",
            "recuperacao": None,
            "avisos": [],
            "arquivos": [{"titulo": "Lista 1", "descricao": "-", "acao_jsf": "x", "id_arquivo": "1"}],
        }
    )
    assert json.loads(text) == {
        "faltas": 0,
        "em_risco": False,
        "unidade_1": "0,0",
        "arquivos": [{"titulo": "Lista 1"}],
    }
    assert "\n" not in text


async def test_screen_tree_only_for_clients_that_declare_the_ui_extension(monkeypatch) -> None:
    reads = 0

    async def fake_flow(*args, **kwargs):
        nonlocal reads
        reads += 1
        return [NotaDisciplina(semestre="2030.1", codigo="AB00001", disciplina="Exemplo", situacao="APROVADO")]

    monkeypatch.setattr(tools_mod, "consultar_notas_frequencia_flow", fake_flow)
    args = {"semestre": "2030.1", "incluir_frequencia_turma": False}
    await invalidate_response_cache()
    try:
        async with Client(mcp) as plain:
            first = await plain.call_tool("consultar_notas_frequencia", args)
            assert first.structured_content is None
            assert json.loads(first.content[0].text)["disciplinas"][0]["codigo"] == "AB00001"
            screen = await plain.call_tool("abrir_login_sigaa", {})
            assert "$prefab" in screen.structured_content  # a requested screen still comes

        async with Client(mcp, extensions=[UiClient()]) as with_ui:
            second = await with_ui.call_tool("consultar_notas_frequencia", args)
            assert "$prefab" in second.structured_content
        assert reads == 1  # both clients share the cached read
    finally:
        await invalidate_response_cache()
