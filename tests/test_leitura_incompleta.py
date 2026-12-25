"""A section SIGAA did not deliver is reported as not read, never as empty."""

from __future__ import annotations

import pytest

import sigaa_mcp.flows.turma_virtual as tv
from sigaa_mcp.schemas import TurmaHistorica
from sigaa_mcp.session import AuthenticationRequiredError

TURMA = TurmaHistorica(semestre="2030.1", codigo="AB00001", disciplina="Exemplo", front_end_id="x1")
VAZIA = "<html><body><div id='conteudo'>Tarefas Nenhum item foi encontrado</div></body></html>"
LISTA = """<html><body><table>
<tr class="destaque"><td colspan="3">2030.1</td></tr></table></body></html>"""
LOGIN = "<html><body><form><input name='user.login'/><input name='user.senha'/></form></body></html>"


class PaginaFalsa:
    def __init__(self, html: str = VAZIA, url: str = "https://exemplo.invalid/sigaa/ava/index.jsf") -> None:
        self.html, self.url, self.visitas = html, url, []

    async def content(self) -> str:
        return self.html

    async def goto(self, url: str, **_kwargs) -> None:
        self.visitas.append(url)


def _abre(resultado):
    async def abrir(_page, _front_end_id):
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    return abrir


async def test_secao_com_falha_ausente_e_vazia_sao_tres_coisas(monkeypatch):
    async def ir(_page, _turma, secao):
        if secao == "arquivos":
            raise TimeoutError("tempo esgotado")
        return secao != "questionarios"

    monkeypatch.setattr(tv, "_abrir_turma_virtual", _abre(True))
    monkeypatch.setattr(tv, "_ir_para_secao", ir)
    c = await tv.ler_turma_unlocked(PaginaFalsa(), TURMA, ["arquivos", "tarefas", "questionarios"])

    assert [(n.turma, n.secao, n.motivo) for n in c.nao_lido] == [("Exemplo", "arquivos", "tempo esgotado")]
    assert c.secoes_lidas == ["tarefas"] and c.secoes_vazias == ["tarefas"]
    assert c.erros == ["arquivos: tempo esgotado", "Seção 'questionarios' indisponível nesta turma."]
    assert "secoes_vazias" not in c.model_dump()


@pytest.mark.parametrize("resultado", [False, TimeoutError("tempo esgotado")])
async def test_turma_que_nao_abre_vira_nao_lido(monkeypatch, resultado):
    monkeypatch.setattr(tv, "_abrir_turma_virtual", _abre(resultado))
    c = await tv.ler_turma_unlocked(PaginaFalsa(), TURMA)
    assert [n.secao for n in c.nao_lido] == ["todas"]
    assert c.erros and not c.secoes_lidas


async def test_pedido_de_login_nao_e_escondido(monkeypatch):
    monkeypatch.setattr(tv, "_abrir_turma_virtual", _abre(AuthenticationRequiredError("entrar de novo")))
    with pytest.raises(AuthenticationRequiredError):
        await tv.ler_turma_unlocked(PaginaFalsa(), TURMA)


async def test_sessao_expirada_entra_de_novo_uma_vez(monkeypatch):
    page = PaginaFalsa(LOGIN)
    entradas = []

    async def entrar(ctx=None, session=None):
        entradas.append(1)
        page.html = LISTA
        return page

    monkeypatch.setattr(tv, "ensure_authenticated_portal", entrar)
    assert await tv.carregar_todas_turmas_unlocked(page) == []
    assert len(entradas) == 1 and len(page.visitas) == 2


async def test_login_que_nao_volta_nao_vira_lista_vazia(monkeypatch):
    page = PaginaFalsa(LOGIN)

    async def entrar(ctx=None, session=None):
        return page

    monkeypatch.setattr(tv, "ensure_authenticated_portal", entrar)
    with pytest.raises(RuntimeError, match="tela de login"):
        await tv.carregar_todas_turmas_unlocked(page)
