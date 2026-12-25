"""Grades, attendance and class pages: the latest semester by default, the others on request."""

from __future__ import annotations

import json

import pytest
from fastmcp import Client

import sigaa_mcp.flows.frequencia as frequencia_mod
from server import mcp
from tests.sigaa_falso import chamar, sigaa  # noqa: F401
from tests.test_texto_curto import UiClient

LINHAS = {
    "consultar_notas_frequencia": "disciplinas",
    "consultar_frequencia_turmas": "turmas",
    "ler_turma_virtual": "turmas",
}


@pytest.mark.parametrize("ferramenta", LINHAS)
@pytest.mark.parametrize(
    ("pedido", "usado", "linhas"),
    [
        (None, "2030.2", ["2030.2", "2030.2"]),
        ("todos", "todos", ["2030.2", "2030.2", "2030.1"]),
        ("2030/1", "2030.1", ["2030.1"]),
        ("2030-1", "2030.1", ["2030.1"]),
    ],
)
async def test_semestre_pedido(sigaa, ferramenta, pedido, usado, linhas):
    resposta = await chamar(ferramenta, semestre=pedido)
    assert resposta["semestre"] == usado
    assert [t["semestre"] for t in resposta[LINHAS[ferramenta]]] == linhas
    assert "semestres_disponiveis" not in resposta


@pytest.mark.parametrize("ferramenta", LINHAS)
async def test_semestre_que_nao_existe_mostra_os_que_existem_e_nao_le_turma(sigaa, ferramenta):
    resposta = await chamar(ferramenta, semestre="2019/2")
    assert resposta["semestre"] == "2019.2"
    assert resposta["semestres_disponiveis"] == ["2030.2", "2030.1"]
    assert LINHAS[ferramenta] not in resposta
    assert "turma" not in sigaa.abertas


async def test_notas_texto_e_tela_com_as_mesmas_disciplinas(sigaa):
    async with Client(mcp, extensions=[UiClient()]) as cliente:
        resposta = await cliente.call_tool("consultar_notas_frequencia", {"semestre": "2030/1"})
    assert [d["disciplina"] for d in json.loads(resposta.content[0].text)["disciplinas"]] == ["EXEMPLO A"]
    tela = json.dumps(resposta.structured_content, ensure_ascii=False)
    assert "EXEMPLO A" in tela and "EXEMPLO B" not in tela
    assert "2030.1" in tela and "2030.2" not in tela


async def test_notas_de_todos_os_semestres_leem_a_frequencia_so_do_mais_recente(sigaa):
    resposta = await chamar("consultar_notas_frequencia", semestre="todos")
    anexadas = [d.get("frequencia_turma") for d in resposta["disciplinas"]]
    assert [f and f["faltas"] for f in anexadas] == [2, 2, None]
    assert all("registros" not in f for f in anexadas if f)  # the lesson log has its own tool
    assert sigaa.abertas.count("frequencia") == 2


async def test_frequencia_de_uma_disciplina_le_so_o_semestre_mais_recente(sigaa):
    resposta = await chamar("consultar_frequencia_turmas", disciplina="EXEMPLO A")
    assert [(t["semestre"], t["faltas"]) for t in resposta["turmas"]] == [("2030.2", 2)]
    assert sigaa.abertas.count("frequencia") == 1


async def test_comparar_disciplina_continua_com_todos_os_semestres(sigaa, monkeypatch):
    async def sem_oferta(*_args, **_kwargs):
        return []

    monkeypatch.setattr(frequencia_mod, "_buscar_turmas_componente_unlocked", sem_oferta)
    resposta = await chamar("comparar_disciplina_semestres", disciplina="EXEMPLO A")
    assert resposta["semestres_cursados"] == ["2030.1", "2030.2"]
    assert [s["semestre"] for s in resposta["semestres"]] == ["2030.1", "2030.2"]
