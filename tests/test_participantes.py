"""Participants of the turmas: each person once, the semester rule, and what could not be read."""

from __future__ import annotations

import pytest

from sigaa_mcp.flows.turma_virtual import listar_participantes_turmas_flow, normalizar_papel
from tests.sigaa_falso import chamar, sigaa  # noqa: F401

FERRAMENTA = "listar_participantes_turmas"


async def test_quem_esta_em_varias_turmas_aparece_uma_vez(sigaa):
    resposta = await chamar(FERRAMENTA, papel="alunos")
    assert [(p["nome"], p["total_turmas_em_comum"]) for p in resposta["participantes_unicos"]] == [
        ("ALUNO DOIS", 2),
        ("ALUNO UM", 1),
    ]
    assert resposta["total_participantes_unicos"] == 2
    assert (resposta["papel_filtro"], resposta["semestre"]) == ("discente", "2030.2")
    assert "por_turma" not in resposta


@pytest.mark.parametrize(
    ("pedido", "lidos"),
    [(None, ["2030.2", "2030.2"]), ("2030/1", ["2030.1"]), ("todos", ["2030.2", "2030.2", "2030.1"])],
)
async def test_le_so_o_semestre_pedido(sigaa, pedido, lidos):
    resposta = await chamar(FERRAMENTA, semestre=pedido, incluir_por_turma=True)
    assert [turma["semestre"] for turma in resposta["por_turma"]] == lidos
    assert sigaa.abertas.count("participantes") == resposta["total_turmas_lidas"] == len(lidos)


async def test_semestre_que_nao_existe_nao_abre_turma(sigaa):
    resposta = await chamar(FERRAMENTA, semestre="2019/2")
    assert resposta["semestres_disponiveis"] == ["2030.2", "2030.1"]
    assert "turma" not in sigaa.abertas


@pytest.mark.parametrize(("defeito", "valor"), [("sem_menu", {"participantes"}), ("sem_pessoas", True)])
async def test_lista_que_nao_veio_nao_parece_turma_vazia(sigaa, defeito, valor):
    setattr(sigaa, defeito, valor)
    resposta = await chamar(FERRAMENTA)
    assert [(item["turma"], item["secao"]) for item in resposta["nao_lido"]] == [
        ("EXEMPLO A", "participantes"),
        ("EXEMPLO B", "participantes"),
    ]
    assert resposta["total_turmas_lidas"] == 0


async def test_papel_todos_traz_todo_mundo(sigaa):
    todos = await chamar(FERRAMENTA, papel="todos")
    assert {p["papel"] for p in todos["participantes_unicos"]} == {"docente", "discente"}
    assert todos == await chamar(FERRAMENTA)


async def test_papel_desconhecido_falha_antes_de_abrir_paginas(sigaa):
    with pytest.raises(ValueError, match="reitor"):
        await listar_participantes_turmas_flow(papel="reitor")
    assert sigaa.abertas == []


@pytest.mark.parametrize(
    ("pedido", "papel"),
    [
        (None, ""),
        (" ", ""),
        ("Todos", ""),
        ("ALUNO", "discente"),
        ("Colegas", "discente"),
        ("Professora", "docente"),
        ("tutores", "monitor"),
    ],
)
def test_nomes_aceitos_para_o_papel(pedido, papel):
    assert normalizar_papel(pedido) == papel
