"""SIGAA refuses a connection now and then: the reading step is repeated, and the answer says when it gave up."""

from __future__ import annotations

import re

import pytest
from playwright.async_api import Error as PlaywrightError

from server import invalidate_response_cache
from sigaa_mcp.auth import ensure_authenticated_portal
from sigaa_mcp.rede import repetir_se_cair
from sigaa_mcp.session import session_manager
from tests.sigaa_falso import chamar, sigaa  # noqa: F401

DESISTIU = "O SIGAA não respondeu em 3 tentativas (net::ERR_CONNECTION_REFUSED)."


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr("sigaa_mcp.rede._ESPERAS_S", (0, 0))


@pytest.mark.parametrize(
    ("ferramenta", "telas"),
    [
        ("consultar_notas_frequencia", "portal boletim turmas turma frequencia"),
        ("listar_avisos_turmas", "portal turmas turma noticias"),
        ("ler_turma_virtual", "turmas turma arquivos referencias avaliacoes tarefas questionarios"),
    ],
)
async def test_pagina_recusada_uma_vez_nao_muda_a_resposta(sigaa, ferramenta, telas):
    esperada = await chamar(ferramenta, semestre="2030.1")
    for tela in telas.split():
        await invalidate_response_cache()
        sigaa.recusas[tela] = 1
        assert await chamar(ferramenta, semestre="2030.1") == esperada, tela
        assert sigaa.recusas[tela] == 0, tela


@pytest.mark.parametrize("tela", ["login", "portal"])  # opening the form, sending it
async def test_login_recusado_uma_vez(sigaa, monkeypatch, tela):
    monkeypatch.setattr(session_manager, "_username", "aluno")
    monkeypatch.setattr(session_manager, "_password", "segredo")
    sigaa.logado = session_manager.authenticated = False
    sigaa.recusas[tela] = 1
    await ensure_authenticated_portal(fresh=True)
    assert session_manager.authenticated
    assert sigaa.recusas[tela] == 0


async def test_lista_de_turmas_sempre_recusada(sigaa):
    sigaa.recusas["turmas"] = 99
    with pytest.raises(Exception, match=re.escape(DESISTIU)):
        await chamar("consultar_frequencia_turmas", semestre="2030.1")
    assert sigaa.abertas == ["turmas"] * 3


@pytest.mark.parametrize("ferramenta", ["consultar_frequencia_turmas", "ler_turma_virtual"])
async def test_turma_sempre_recusada_fica_como_nao_lida(sigaa, ferramenta):
    sigaa.recusas["turma"] = 99
    resposta = await chamar(ferramenta, semestre="2030.1")
    assert resposta["nao_lido"][0]["motivo"].startswith(DESISTIU)
    assert sigaa.abertas.count("turma") == 3


@pytest.mark.parametrize(
    ("falha", "vezes"),
    [
        ("Page.goto: net::ERR_EMPTY_RESPONSE at https://exemplo/", 3),
        ('Page.goto: Navigation to "a" is interrupted by another navigation to "chrome-error://chromewebdata/"', 3),
        ("Page.goto: Timeout 45000ms exceeded.", 1),
        ("Page.goto: net::ERR_ABORTED at https://exemplo/", 1),
    ],
)
async def test_so_a_falta_de_resposta_e_repetida(falha, vezes):
    tentativas = []

    @repetir_se_cair
    async def passo() -> None:
        tentativas.append(falha)
        raise PlaywrightError(falha)

    with pytest.raises(RuntimeError if vezes > 1 else PlaywrightError):
        await passo()
    assert len(tentativas) == vezes
