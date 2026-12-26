"""Pages opened by each tool, counted: the portal once at most, and a list of turmas still open is used."""

from __future__ import annotations

import pytest

from sigaa_mcp.auth import ensure_authenticated_portal
from sigaa_mcp.config import settings
from sigaa_mcp.flows.academico import obter_resumo_portal_flow
from sigaa_mcp.flows.frequencia import _abrir_turma_virtual
from sigaa_mcp.session import AuthenticationRequiredError, session_manager
from tests.sigaa_falso import chamar, sigaa  # noqa: F401

LISTA = f"{settings.base_url}/sigaa/portais/discente/turmas.jsf"


@pytest.fixture
def com_senha(monkeypatch):
    monkeypatch.setattr(session_manager, "_username", "aluno")
    monkeypatch.setattr(session_manager, "_password", "segredo")


@pytest.mark.parametrize(
    ("ferramenta", "paginas"),
    [
        ("consultar_notas_frequencia", "portal boletim turmas turma frequencia"),
        ("consultar_frequencia_turmas", "turmas turma frequencia"),
        ("listar_avisos_turmas", "portal turmas turma noticias noticia"),
        ("listar_atividades_pendentes", "portal turmas turma tarefas questionarios avaliacoes"),
        (
            "ler_turma_virtual",
            "turmas turma noticias noticia arquivos referencias avaliacoes tarefas questionarios",
        ),
        ("listar_participantes_turmas", "turmas turma participantes"),
    ],
)
async def test_paginas_abertas_por_ferramenta(sigaa, ferramenta, paginas):
    resposta = await chamar(ferramenta, semestre="2030.1")
    assert sigaa.abertas == paginas.split()
    assert "nao_lido" not in resposta


@pytest.mark.parametrize(
    ("ferramenta", "vezes"),
    [
        ("consultar_notas_frequencia", 1),
        ("consultar_frequencia_turmas", 0),
        ("listar_avisos_turmas", 1),
        ("listar_atividades_pendentes", 1),
        ("ler_turma_virtual", 1),
        ("listar_participantes_turmas", 1),
    ],
)
async def test_portal_abre_no_maximo_uma_vez_depois_de_outra_leitura(sigaa, ferramenta, vezes):
    await chamar("consultar_frequencia_turmas", semestre="2030.2")
    sigaa.abertas.clear()
    await chamar(ferramenta, semestre="2030.1")
    assert sigaa.abertas.count("portal") == vezes


async def test_resumo_do_painel_abre_o_portal_uma_vez(sigaa):
    sigaa.tela = "turma"
    await obter_resumo_portal_flow()
    assert sigaa.abertas == ["portal"]


# ---------------------------------------------------------------------------- abrir uma turma
@pytest.mark.parametrize(
    ("antes", "id_turma", "abriu", "paginas"),
    [
        ("lista", "A1", True, "turmas turma"),
        ("lista", "F9", False, "turmas turmas"),
        ("portal", "A1", True, "turmas turma"),
        ("portal", "F9", False, "turmas"),
    ],
)
async def test_link_presente_e_ausente(sigaa, antes, id_turma, abriu, paginas):
    if antes == "lista":
        await sigaa.goto(LISTA)
    assert await _abrir_turma_virtual(sigaa, id_turma) is abriu
    assert sigaa.abertas == paginas.split()


async def test_dentro_de_uma_turma_a_lista_e_aberta_de_novo(sigaa):
    await sigaa.goto(LISTA)
    for id_turma in ("A2", "B2"):
        assert await _abrir_turma_virtual(sigaa, id_turma)
        assert sigaa.url == LISTA  # the address is the same, only the menu tells them apart
    assert sigaa.abertas == ["turmas", "turma", "turmas", "turma"]


async def test_sessao_vencida_ao_abrir_a_turma_entra_de_novo(sigaa, com_senha):
    sigaa.logado = False
    assert await _abrir_turma_virtual(sigaa, "A1")
    assert sigaa.abertas[-4:] == ["login", "portal", "turmas", "turma"]


async def test_sessao_vencida_sem_senha_nao_e_turma_inexistente(sigaa):
    sigaa.logado = False
    with pytest.raises(AuthenticationRequiredError):
        await _abrir_turma_virtual(sigaa, "A1")


async def test_clique_na_turma_que_cai_no_login_e_relatado(sigaa):
    sigaa.expira_em = "turma"
    resposta = await chamar("consultar_frequencia_turmas", semestre="2030.1")
    assert resposta["nao_lido"][0]["motivo"] == "A sessão do SIGAA expirou."


async def test_turma_que_abre_sem_o_menu_nao_e_turma_sem_frequencia(sigaa, monkeypatch):
    monkeypatch.setattr(sigaa, "_na_turma", lambda: False)
    resposta = await chamar("consultar_frequencia_turmas", semestre="2030.1")
    assert resposta["nao_lido"][0]["motivo"] == "A página da turma virtual veio sem o menu."


async def test_sessao_que_vence_no_meio_da_leitura(sigaa, com_senha):
    sigaa.itens["tarefas"] = ["Tarefa 1"]
    sigaa.expira_em = "tarefas"
    resposta = await chamar("ler_turma_virtual", semestre="2030.1", secoes=["tarefas"])
    assert "nao_lido" not in resposta
    assert sigaa.abertas[-4:] == ["portal", "turmas", "turma", "tarefas"]


async def test_sessao_que_vence_no_meio_da_leitura_sem_senha_pede_login(sigaa):
    sigaa.expira_em = "tarefas"
    resposta = await chamar("ler_turma_virtual", semestre="2030.1", secoes=["tarefas"])
    assert resposta["autenticado"] is False


# ---------------------------------------------------------------------------- abrir o portal
@pytest.mark.parametrize(("nova", "paginas"), [(True, ["portal"]), (False, [])])
async def test_portal_ja_aberto_so_abre_de_novo_a_pedido(sigaa, nova, paginas):
    await ensure_authenticated_portal(fresh=nova)
    assert sigaa.abertas == paginas


async def test_login_na_mesma_chamada_nao_abre_o_portal_duas_vezes(sigaa, com_senha):
    sigaa.logado = session_manager.authenticated = False
    await chamar("listar_avisos_turmas", semestre="2030.1")
    assert sigaa.abertas.count("portal") == 1


async def test_portal_que_nao_carrega_nao_vira_pedido_de_login(sigaa):
    sigaa.falhas = {"portal"}
    with pytest.raises(TimeoutError):
        await ensure_authenticated_portal(fresh=True)
    assert session_manager.authenticated
