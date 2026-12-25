"""``consultar_diploma``: it only reads, and no other student leaves the list of aptos (invented data only)."""

from __future__ import annotations

import inspect
import io
import json
import logging
from datetime import datetime
from functools import partial

import pytest
from bs4 import BeautifulSoup
from loguru import logger

from sigaa_mcp import estado
from sigaa_mcp.config import settings
from sigaa_mcp.flows import diploma
from sigaa_mcp.parsers_diploma import (
    parse_aptos_html,
    parse_diploma_digital_html,
    parse_documentos_pedido_html,
    parse_pedidos_diploma_html,
)
from sigaa_mcp.session import SigaaSessionManager
from sigaa_mcp.ui_components import serialize_summary_json
from tests import diploma_falso as falsas
from tests.diploma_falso import AVISO_APTOS, MATRICULA, NOME, OUTRA_MATRICULA, OUTRO_NOME, PEDIDO
from tests.sigaa_falso import chamar, sigaa  # noqa: F401

COLUNAS = ("Matrícula", "Nome", "Curso", "Situação")
MINHA = (MATRICULA, NOME, "CURSO DE EXEMPLO", "APTO")
OUTRA = (OUTRA_MATRICULA, OUTRO_NOME, "OUTRO CURSO", "INAPTO")
DADOS = {"Curso": "CURSO DE EXEMPLO", "Situação": "APTO"}
DOCUMENTOS = [{"documento": "RG"}, {"documento": "Título de Eleitor"}]
HOJE = {
    "aptos": {"publicada": False, "aviso": AVISO_APTOS},
    "pedidos": [{"data": PEDIDO[0], "status": PEDIDO[1], "documentos": DOCUMENTOS}],
    "diploma_digital": {"emitido": False},
}


# ---------------------------------------------------------------------------------------------- parsers
def test_pedidos_e_situacao_de_cada_documento():
    html = falsas.pedidos(PEDIDO, ("05/03/2030 às 10:00", "VALIDADO"))
    assert parse_pedidos_diploma_html(html) == [
        {"data": PEDIDO[0], "status": PEDIDO[1]},
        {"data": "05/03/2030 às 10:00", "status": "VALIDADO"},
    ]
    html = falsas.documentos(("RG", "VALIDADO"), ("Foto", ""), colunas=("Descrição", "Situação", ""))
    assert parse_documentos_pedido_html(html) == [{"documento": "RG", "situacao": "VALIDADO"}, {"documento": "Foto"}]


@pytest.mark.parametrize(
    ("colunas", "linhas", "dados"),
    [
        pytest.param(COLUNAS, [OUTRA, MINHA], DADOS, id="pela matrícula"),
        pytest.param(COLUNAS[1:], [OUTRA[1:], MINHA[1:]], DADOS, id="pelo nome, sem matrícula na lista"),
        pytest.param(COLUNAS[1:], [MINHA[1:], MINHA[1:]], None, id="dois com o mesmo nome"),
        pytest.param(COLUNAS, [(OUTRA_MATRICULA, *MINHA[1:])], None, id="mesmo nome, outra matrícula"),
        pytest.param(COLUNAS, [OUTRA], None, id="fora da lista"),
        pytest.param(COLUNAS[:2] * 2, [(*MINHA[:2], *OUTRA[:2])], {}, id="dois alunos por linha"),
        pytest.param(("Nome", "Nome"), [(NOME, OUTRO_NOME)], {}, id="dois nomes por linha"),
    ],
)
def test_lista_de_aptos_so_mostra_a_propria_linha(colunas, linhas, dados):
    lida = parse_aptos_html(falsas.aptos(colunas, *linhas), MATRICULA, NOME)
    assert lida["publicada"] is True and lida["na_lista"] is (dados is not None) and lida.get("dados") == dados
    assert not [valor for valor in (OUTRO_NOME, OUTRA_MATRICULA, "OUTRO CURSO") if valor in str(lida)]


def test_diploma_digital():
    ler = partial(parse_diploma_digital_html, matricula=MATRICULA, nome=NOME)
    colunas, linha = ("Nome", "Curso", "Data de Emissão"), (NOME, "CURSO DE EXEMPLO", "05/03/2030")
    dados = {"Curso": "CURSO DE EXEMPLO", "Data de Emissão": "05/03/2030"}
    assert ler(falsas.digital(linha, colunas=colunas)) == {"emitido": True, "dados": dados}
    assert list(ler(falsas.digital(linha[1:], colunas=colunas[1:]))) == ["aviso"], "pode ser de outra pessoa"


def test_cada_parser_so_aceita_a_sua_pagina():
    aluno = {"matricula": MATRICULA, "nome": NOME}
    parsers = {
        "aptos": partial(parse_aptos_html, **aluno),
        "pedidos": parse_pedidos_diploma_html,
        "Visualizar": parse_documentos_pedido_html,
        "digital": partial(parse_diploma_digital_html, **aluno),
    }
    for dono, parser in parsers.items():
        assert [tela for tela, html in falsas.paginas().items() if parser(html) is not None] == [dono]


# ------------------------------------------------------------ páginas inventadas no Chromium de verdade
@pytest.fixture
async def chromium(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "base_url", "https://exemplo.invalid")
    monkeypatch.setattr(settings, "storage_state_path", tmp_path / "storage_state.json")
    monkeypatch.setattr(settings, "browser_timeout_ms", 5000)
    monkeypatch.setattr("sigaa_mcp.rede._ESPERAS_S", (0.2, 1))  # Chromium needs time to leave the failed page
    monkeypatch.setattr(estado, "agora", lambda: datetime(2030, 3, 5, 10, 0))
    mgr = SigaaSessionManager()
    mgr._username, mgr._password, mgr.authenticated = "usuario.exemplo", "", True
    falso = falsas.SigaaNoChromium(mgr)
    try:
        async with mgr.lock:
            page = await mgr.ensure_browser_page()
            await page.route("**/*", falso.responder)
            page.on("dialog", falso.confirmar)
        yield falso
    finally:
        await mgr.close()


async def consultar(falso) -> dict:
    """The answer. Whatever the pages were, nothing was cancelled, created or even about to be."""
    falso.acoes.clear()
    resposta = json.loads(serialize_summary_json(await diploma.consultar_diploma_flow(session=falso.mgr)))
    assert not [acao for acao in falso.acoes if acao.startswith(("Cancelar", "Cadastrar"))]
    assert falso.confirmacoes == []
    assert resposta.pop("lido_em") == "2030-03-05 10:00"
    return resposta


async def test_abre_o_pedido_e_nunca_cancela_nem_cadastra(chromium):
    for icones in (("Visualizar", "Cancelar"), ("Cancelar", "Visualizar")):
        chromium.paginas["pedidos"] = falsas.pedidos(PEDIDO, icones=icones)
        assert await consultar(chromium) == HOJE, icones
        assert chromium.acoes == ["portal", "aptos", "pedidos", "Visualizar 1", "portal", "digital"]


async def test_pedido_so_com_o_icone_de_cancelar_fica_sem_documentos(chromium):
    chromium.paginas["pedidos"] = falsas.pedidos(PEDIDO, icones=("Cancelar",))
    resposta = await consultar(chromium)
    motivo = f"Pedido de {PEDIDO[0]}: a lista não mostra um link 'Visualizar Solicitação' só deste pedido"
    assert resposta.pop("nao_lido") == [{"secao": "documentos", "motivo": motivo}]
    assert resposta == {**HOJE, "pedidos": [{"data": PEDIDO[0], "status": PEDIDO[1]}]}


async def test_link_que_pede_confirmacao_nao_e_clicado_nem_com_o_icone_errado(chromium):
    trocada = falsas.pedidos(PEDIDO).replace("Cancelar Solicitação", "Visualizar Solicitação")
    chromium.paginas["pedidos"] = trocada
    assert await consultar(chromium) == HOJE
    assert "Visualizar 1" in chromium.acoes
    assert len(BeautifulSoup(trocada, "lxml").select(diploma._VISUALIZAR)) == 1
    assert inspect.getsource(diploma).count(".click(") == 1, "o único clique do módulo é o de visualizar"


async def test_as_paginas_inventadas_denunciam_o_clique_proibido(chromium):
    """Positive control of the tests above: here the forbidden links are clicked, and it shows."""
    for icone, acao in (("Cancelar", "Cancelar 1"), ("Cadastrar Nova", "Cadastrar Nova 0")):
        async with chromium.mgr.lock:
            await diploma.ler_pedidos_unlocked(session=chromium.mgr)
            page = await chromium.mgr.ensure_browser_page()
            async with page.expect_navigation():
                await page.click(f"a:has(img[title='{icone} Solicitação'])")
        assert chromium.acoes[-1] == acao
    assert chromium.confirmacoes == ["Deseja confirmar a operação?"]


async def test_cada_pedido_com_os_seus_documentos(chromium):
    chromium.paginas["pedidos"] = falsas.pedidos(PEDIDO, ("05/03/2030 às 10:00", "VALIDADO"))
    resposta = await consultar(chromium)
    assert resposta["pedidos"] == [
        *HOJE["pedidos"],
        {"data": "05/03/2030 às 10:00", "status": "VALIDADO", "documentos": DOCUMENTOS},
    ]
    assert chromium.acoes[2:-2] == ["pedidos", "Visualizar 1", "portal", "pedidos", "Visualizar 2"]


async def test_pagina_recusada_uma_vez_nao_muda_a_resposta(chromium):
    for tela in chromium.paginas:
        chromium.recusas = {tela: 1}
        assert await consultar(chromium) == HOJE, tela
        assert chromium.recusas == {tela: 0}


async def test_menu_sem_o_item(chromium):
    chromium.paginas["portal"] = falsas.portal(menu=(diploma._APTOS, diploma._PEDIDOS))
    resposta = await consultar(chromium)
    motivo = "o menu do Portal do Discente veio sem este item"
    assert resposta.pop("nao_lido") == [{"secao": "diploma_digital", "motivo": motivo}]
    assert resposta == {parte: lida for parte, lida in HOJE.items() if parte != "diploma_digital"}


async def test_portal_devolvido_sem_o_menu_e_aberto_de_novo(chromium):
    chromium.paginas["aptos"] = falsas.aptos_nao_publicada().replace("_cmItemList", "_outra")
    assert await consultar(chromium) == HOJE
    assert chromium.acoes == ["portal", "aptos", "portal", "pedidos", "Visualizar 1", "portal", "digital"]


# ---------------------------------------------------------------------- a ferramenta no SIGAA simulado
@pytest.fixture
def simulado(sigaa, tmp_path, monkeypatch):  # noqa: F811
    """Without requests, because this SIGAA has no rows to look for a link in: that is for Chromium."""
    monkeypatch.setattr(settings, "storage_state_path", tmp_path / "storage_state.json")
    monkeypatch.setattr("sigaa_mcp.rede._ESPERAS_S", (0, 0))
    sigaa.telas = falsas.com_diploma(sigaa)
    sigaa.telas["pedidos"] = falsas.pedidos()
    return sigaa


async def test_sem_nenhum_pedido(simulado):
    resposta = await chamar("consultar_diploma")
    assert resposta.pop("lido_em")
    assert resposta == {"aptos": HOJE["aptos"], "diploma_digital": HOJE["diploma_digital"]}
    assert simulado.abertas == ["portal", "aptos", "pedidos", "portal", "digital"]


@pytest.mark.parametrize(
    ("tela", "secao"), [("aptos", "aptos"), ("pedidos", "pedidos"), ("digital", "diploma_digital")]
)
async def test_parte_que_falha_nao_derruba_as_outras(simulado, tela, secao):
    inteira = await chamar("consultar_diploma")
    simulado.recusas[tela] = 3
    recusada = await chamar("consultar_diploma")
    simulado.telas[tela] = "<h2>Portal do Discente > Outra página</h2>"
    trocada = await chamar("consultar_diploma")
    for resposta, motivo in (
        (recusada, "O SIGAA não respondeu em 3 tentativas (net::ERR_CONNECTION_REFUSED). "),
        (trocada, "o SIGAA abriu uma página diferente da esperada"),
    ):
        [falha] = resposta.pop("nao_lido")
        assert falha["secao"] == secao and falha["motivo"].startswith(motivo)
        outras = set(inteira) - {"lido_em", secao}
        assert {parte: resposta[parte] for parte in outras} == {parte: inteira[parte] for parte in outras}
        assert secao not in resposta


async def test_sem_login_e_sem_sigaa(simulado):
    simulado.recusas["portal"] = 3
    with pytest.raises(Exception, match="O SIGAA não respondeu em 3 tentativas"):
        await chamar("consultar_diploma")
    simulado.logado = False
    assert (await chamar("consultar_diploma"))["autenticado"] is False


@pytest.mark.parametrize("titulo", ["Alunos Aptos a Colar Grau", "Relação de Alunos"])
async def test_dados_de_outros_alunos_nao_saem_nem_ficam(simulado, tmp_path, caplog, titulo):
    """Not in the answers, not in the state on disk and not in the logs, even when the page is not recognized."""
    caplog.set_level(logging.DEBUG)
    registro, cpf = io.StringIO(), "111.111.111-11"
    destino = logger.add(registro, level="TRACE")
    try:
        respostas = [await chamar("consultar_novidades")]
        lista = falsas.aptos((*COLUNAS, "CPF"), (*OUTRA, cpf), (*MINHA, falsas.CPF))
        simulado.telas["aptos"] = lista.replace("Alunos Aptos a Colar Grau", titulo)
        respostas += [await chamar("consultar_diploma"), await chamar("consultar_novidades", idade_maxima_min=0)]
    finally:
        logger.remove(destino)

    _, andamento, novidades = respostas
    if titulo == "Alunos Aptos a Colar Grau":
        publicada = {"publicada": True, "na_lista": True, "dados": DADOS}
        assert andamento["aptos"] == publicada
        assert [n for n in novidades["novidades"] if n["tipo"] == "aptos"][0].items() >= publicada.items()
    else:
        assert andamento["nao_lido"][0]["secao"] == novidades["nao_lido"][0]["secao"] == "aptos"
    guardado = [arquivo.read_text(encoding="utf-8") for arquivo in tmp_path.rglob("*") if arquivo.is_file()]
    assert guardado and registro.getvalue()
    tudo = "\n".join([str(respostas), registro.getvalue(), caplog.text, *guardado])
    assert not [valor for valor in (OUTRO_NOME, OUTRA_MATRICULA, "OUTRO CURSO", cpf, falsas.CPF) if valor in tudo]
