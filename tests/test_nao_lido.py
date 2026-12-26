"""What was not read is shown, and only complete answers stay in the 3-minute response cache."""

from __future__ import annotations

import json

import pytest
from fastmcp import Client
from fastmcp.tools.base import ToolResult

import sigaa_mcp.flows.turma_virtual as tv
from server import mcp
from sigaa_mcp.flows.turmas import _click_ava_menu_item
from sigaa_mcp.schemas import TurmaHistorica
from sigaa_mcp.session import session_manager
from tests.sigaa_falso import Turma, chamar, sigaa  # noqa: F401
from tests.test_texto_curto import UiClient

LEITURAS = [
    ("consultar_notas_frequencia", "frequencia"),
    ("consultar_frequencia_turmas", "frequencia"),
    ("listar_avisos_turmas", "noticias"),
    ("listar_atividades_pendentes", "tarefas"),
    ("ler_turma_virtual", "arquivos"),
]
PARTICIPANTES = ("listar_participantes_turmas", "participantes")
SEM_TELA = {"consultar_frequencia_turmas", "ler_turma_virtual", "listar_participantes_turmas"}


async def chamar_com_tela(ferramenta: str, **argumentos) -> ToolResult:
    async with Client(mcp, extensions=[UiClient()]) as cliente:
        return await cliente.call_tool(ferramenta, argumentos)


@pytest.mark.parametrize(("ferramenta", "secao"), [*LEITURAS, PARTICIPANTES])
async def test_falha_aparece_e_so_a_resposta_completa_fica_guardada(sigaa, ferramenta, secao):
    sigaa.falhas = {secao}
    incompleta = await chamar(ferramenta)
    assert incompleta["nao_lido"] == [
        {"turma": turma, "secao": secao, "motivo": "tempo esgotado"} for turma in ("EXEMPLO A", "EXEMPLO B")
    ]

    sigaa.falhas = set()
    completa = await chamar(ferramenta)
    assert "nao_lido" not in completa

    sigaa.abertas.clear()
    assert await chamar(ferramenta) == completa
    com_tela = await chamar_com_tela(ferramenta)
    assert json.loads(com_tela.content[0].text) == completa
    assert ("$prefab" in (com_tela.structured_content or {})) is (ferramenta not in SEM_TELA)
    assert sigaa.abertas == []


@pytest.mark.parametrize(("ferramenta", "secao"), LEITURAS)
async def test_secao_que_a_turma_nao_tem_no_menu_nao_e_falha(sigaa, ferramenta, secao):
    sigaa.sem_menu = {secao}
    assert "nao_lido" not in await chamar(ferramenta)


async def test_pedido_de_login_nao_fica_guardado(sigaa):
    sigaa.logado = False
    assert (await chamar("consultar_notas_frequencia"))["autenticado"] is False
    sigaa.logado = session_manager.authenticated = True
    assert (await chamar("consultar_notas_frequencia"))["total_disciplinas"] == 2


async def test_so_diz_que_nao_ha_pendencias_quando_tudo_foi_lido(sigaa):
    nada = "Nenhuma pendência aberta encontrada"
    assert "Nenhuma tarefa" in (await chamar("listar_atividades_pendentes"))["observacao"]
    assert nada in json.dumps((await chamar_com_tela("listar_atividades_pendentes")).structured_content, ensure_ascii=False)

    sigaa.falhas = {"questionarios"}
    for semestre in ("2030.1", "2019.2"):  # a section that failed; no turma at all
        resposta = await chamar_com_tela("listar_atividades_pendentes", semestre=semestre)
        assert json.loads(resposta.content[0].text).get("total_atividades") == 0
        assert "observacao" not in json.loads(resposta.content[0].text)
        assert nada not in json.dumps(resposta.structured_content, ensure_ascii=False)


@pytest.mark.parametrize("tela", ["frequencia", "turmas"])
async def test_notas_nao_dizem_que_a_frequencia_foi_anexada_quando_ela_falhou(sigaa, tela):
    anexada = await chamar("consultar_notas_frequencia", semestre="2030.1")
    assert "anexado ao semestre 2030.1" in anexada["fontes_de_faltas"]["frequencia_turma"]

    sigaa.falhas = {tela}
    resposta = await chamar("consultar_notas_frequencia")
    assert resposta["fontes_de_faltas"]["frequencia_turma"] == "Não anexado nesta consulta."
    assert {n["secao"] for n in resposta["nao_lido"]} == {"frequencia"}
    assert resposta["total_disciplinas"] == 2


async def test_frequencia_que_nao_foi_lida_nao_mostra_zero_faltas(sigaa):
    sigaa.falhas = {"frequencia"}
    [turma] = (await chamar("consultar_frequencia_turmas", semestre="2030.1"))["turmas"]
    assert turma["erro"] == "tempo esgotado"
    assert "faltas" not in turma and "presencas" not in turma


@pytest.mark.parametrize("ferramenta", ["listar_avisos_turmas", "ler_turma_virtual"])
@pytest.mark.parametrize(
    ("problema", "motivo"),
    [
        ({"falhas": {"noticia"}}, "tempo esgotado"),
        ({"sem_link": True}, "a lista não tem o link 'Visualizar' deste aviso"),
    ],
)
async def test_texto_de_aviso_que_nao_abre_e_relatado(sigaa, ferramenta, problema, motivo):
    for nome, valor in problema.items():
        setattr(sigaa, nome, valor)
    resposta = await chamar(ferramenta, semestre="2030.1")
    [aviso] = resposta["avisos"] if "avisos" in resposta else resposta["turmas"][0]["noticias"]
    assert aviso["titulo"] == "Aviso 1" and "conteudo" not in aviso
    assert resposta["nao_lido"] == [
        {"turma": "EXEMPLO A", "secao": "noticias", "motivo": f"Texto de 'Aviso 1': {motivo}"}
    ]


async def test_limite_de_turmas_por_consulta_aparece(sigaa):
    sigaa.turmas = [Turma("2030.2", f"AB{n:05}", f"EXEMPLO {n}", f"C{n}") for n in range(12)]
    resposta = await chamar("ler_turma_virtual", secoes=["topicos"])
    assert resposta["total_turmas"] == 10
    assert [n["turma"] for n in resposta["nao_lido"]] == ["2 turmas"]


async def test_sessao_que_vence_no_clique_do_menu_nao_vira_secao_vazia(sigaa):
    sigaa.tela, sigaa.logado = "turma", False
    with pytest.raises(RuntimeError, match="expirou"):
        await _click_ava_menu_item(sigaa, "tarefas")


async def test_pagina_sem_menu_e_falha_e_nao_secao_ausente(sigaa, monkeypatch):
    async def abre_pagina_sem_menu(_page, _front_end_id):
        return True

    monkeypatch.setattr(tv, "_abrir_turma_virtual", abre_pagina_sem_menu)
    with pytest.raises(RuntimeError, match="sem o menu"):
        await tv._ir_para_secao(sigaa, TurmaHistorica(disciplina="Exemplo", front_end_id="x1"), "tarefas")
