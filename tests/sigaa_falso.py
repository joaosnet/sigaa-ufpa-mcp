"""An invented SIGAA for offline tests: the real tools and flows read its pages.

``abertas`` lists every page opened, in order. ``falhas`` (pages that time out), ``recusas`` (how many of the
next openings of a page are refused), ``sem_menu`` (sections that the turmas do not have), ``sem_link``
(notices that cannot be opened), ``sem_pessoas`` (an empty list of participants), ``logado`` and ``expira_em``
(the page on which the session ends, once) make it misbehave.
"""

from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from typing import Callable, NamedTuple

import pytest
from fastmcp import Client
from playwright.async_api import Error as PlaywrightError

from server import invalidate_response_cache, mcp
from sigaa_mcp.config import settings
from sigaa_mcp.session import session_manager

_ENDERECOS = {
    "/sigaa/verPortalDiscente.do": "portal",
    "/sigaa/portais/discente/turmas.jsf": "turmas",
    "/sigaa/verTelaLogin.do": "login",
}
_MENU = {
    "notícias": "noticias",
    "arquivos": "arquivos",
    "referências": "referencias",
    "avaliações": "avaliacoes",
    "tarefas": "tarefas",
    "questionários": "questionarios",
    "frequência": "frequencia",
    "participantes": "participantes",
}


def _pessoa(nome: str, **campos: str) -> str:
    linhas = "".join(f"{rotulo}: <em>{valor}</em><br/>" for rotulo, valor in campos.items())
    return f"<td><strong>{nome}</strong><br/>{linhas}</td>"


class Turma(NamedTuple):
    semestre: str
    codigo: str
    nome: str
    id: str


class _Alvo:
    """A locator or an element handle. ``links()`` gives what each link opens, looked up at each use."""

    def __init__(self, links: Callable[[], list]) -> None:
        self.links = links

    @property
    def first(self) -> "_Alvo":
        return self.nth(0)

    def nth(self, indice: int) -> "_Alvo":
        return _Alvo(lambda: self.links()[indice : indice + 1])

    def as_element(self) -> "_Alvo | None":
        return self if self.links() else None

    async def count(self) -> int:
        return len(self.links())

    async def click(self) -> None:
        self.links()[0]()

    async def evaluate(self, _js: str) -> None:
        self.links()[0]()

    async def fill(self, _texto: str) -> None:
        """The login form accepts any credentials."""


class SigaaFalso:
    """Plays the Playwright page. As in JSF, only ``goto`` changes the address."""

    def __init__(self) -> None:
        self.turmas = [
            Turma("2030.2", "AB00001", "EXEMPLO A", "A2"),
            Turma("2030.2", "AB00002", "EXEMPLO B", "B2"),
            Turma("2030.1", "AB00001", "EXEMPLO A", "A1"),
        ]
        self.itens: dict[str, list[str]] = {"noticias": ["Aviso 1"]}
        self.alunos = {"A2": ["ALUNO UM", "ALUNO DOIS"], "B2": ["ALUNO DOIS"], "A1": ["ALUNO TRES"]}
        self.sem_pessoas = False
        self.turma_aberta = ""
        self.abertas: list[str] = []
        self.falhas: set[str] = set()
        self.recusas: dict[str, int] = {}
        self.sem_menu: set[str] = set()
        self.sem_link = False
        self.texto_noticia = "Texto completo do aviso."
        self.logado = True
        self.expira_em = ""
        self.tela, self.url = "portal", f"{settings.base_url}/sigaa/verPortalDiscente.do"

    def abrir(self, tela: str) -> None:
        if tela == self.expira_em:
            self.logado, self.expira_em = False, ""
        if not self.logado:
            tela, self.url = "login", f"{settings.base_url}/sigaa/verTelaLogin.do"
        self.abertas.append(tela)
        if tela in self.falhas:
            raise TimeoutError("tempo esgotado")
        if self.recusas.get(tela):
            self.recusas[tela] -= 1
            self.tela, self.url = "erro", "chrome-error://chromewebdata/"
            raise PlaywrightError("net::ERR_CONNECTION_REFUSED")
        self.tela = tela

    def _entrar(self) -> None:
        self.logado, self.url = True, f"{settings.base_url}/sigaa/verPortalDiscente.do"
        self.abrir("portal")

    async def goto(self, url: str, **_) -> None:
        self.url = url
        self.abrir(_ENDERECOS[url.removeprefix(settings.base_url)])

    @asynccontextmanager
    async def expect_navigation(self, **_):
        yield

    async def evaluate(self, _js: str, _acao: str) -> None:
        self.abrir("boletim")

    async def evaluate_handle(self, _js: str, palavra: str) -> _Alvo:
        tela = _MENU.get(palavra)
        existe = self._na_turma() and tela and tela not in self.sem_menu
        return _Alvo(lambda: [lambda: self.abrir(tela)] if existe else [])

    def locator(self, seletor: str) -> _Alvo:
        return _Alvo(lambda: self._links(seletor))

    def _links(self, seletor: str) -> list:
        if seletor == "#formMenu":
            return [None] if self._na_turma() else []
        if turma := re.fullmatch(r"a\[onclick\*='(\w+)'\]", seletor):
            # Inside a turma too: only the menu tells it from the list.
            existe = self.tela in {"turmas", "turma"} and turma[1] in {t.id for t in self.turmas}
            return [lambda: self._abrir_turma(turma[1])] if existe else []
        if self.tela == "login":
            return [self._entrar]
        if "Visualizar" in seletor and self.tela == "noticias" and not self.sem_link:
            return [lambda: self.abrir("noticia")] * len(self.itens["noticias"])
        return []

    def _abrir_turma(self, id_turma: str) -> None:
        self.turma_aberta = id_turma
        self.abrir("turma")

    def _na_turma(self) -> bool:
        return self.tela not in {"portal", "boletim", "turmas", "login", "erro"}

    async def content(self) -> str:
        if self.tela == "erro":
            return "<html></html>"
        if self.tela == "login":
            return "<form><input name='user.login'><input name='user.senha'></form>"
        if self.tela == "portal":
            return "<div id='perfil-docente'></div>"
        if self.tela == "boletim":
            return "".join(
                f"<table class='tabelaRelatorio'><caption>{t.semestre}</caption>"
                "<tr><th>Código</th><th>Disciplina</th><th>Resultado</th><th>Faltas</th></tr>"
                f"<tr><td>{t.codigo}</td><td>{t.nome}</td><td>E</td><td>1</td></tr></table>"
                for t in self.turmas
            )
        if self.tela == "turmas":
            return "<table>{}</table>".format(
                "".join(
                    f"<tr><td>{t.semestre}</td></tr><tr><td>{t.codigo} - {t.nome}</td><td>Turma 01</td>"
                    f"""<td><a onclick="jsfcljs(f,{{'frontEndIdTurma':'{t.id}'}},'');"></a></td></tr>"""
                    for t in self.turmas
                )
            )
        if self.tela == "noticia":
            corpo = f"<table><tr><th>Texto:</th><td>{self.texto_noticia}</td></tr></table>"
        elif self.tela == "frequencia":
            corpo = (
                "<table class='listing'><tr><th>Data</th></tr><tr><td>02/09/2030</td><td>2 Falta(s)</td></tr></table>"
                "Frequência: 10 Número de aulas ministradas: 12 "
                "Número de aulas definidas pela CH do componente: 60"
            )
        elif self.tela == "participantes" and not self.sem_pessoas:
            docente = _pessoa("DOCENTE DE EXEMPLO", Departamento="DEPARTAMENTO DE EXEMPLO")
            alunos = "".join(_pessoa(n, Curso="CURSO DE EXEMPLO") for n in self.alunos.get(self.turma_aberta, []))
            corpo = "".join(
                f"<fieldset><legend>{titulo}</legend></fieldset><table class='participantes'><tr>{pessoas}</tr></table>"
                for titulo, pessoas in (("Professores (1)", docente), ("Alunos", alunos))
            )
        elif itens := self.itens.get(self.tela):
            linhas = "".join(f"<tr><td>{i}</td><td>10/09/2030</td></tr>" for i in itens)
            corpo = f"<table class='listing'>{linhas}</table>"
        else:
            corpo = "Nenhum item foi encontrado"
        return f"<form id='formMenu'></form>{corpo}"


@pytest.fixture
async def sigaa(monkeypatch):
    """The global session, logged in and on the portal, with the invented page in place of Chromium."""
    falso = SigaaFalso()

    async def pagina() -> SigaaFalso:
        return falso

    async def continua_aberta() -> None:
        """The server closes the session when a client leaves; here it outlives each ``chamar``."""

    monkeypatch.setattr(session_manager, "ensure_browser_page", pagina)
    monkeypatch.setattr(session_manager, "close", continua_aberta)
    monkeypatch.setattr(session_manager, "_username", "")
    monkeypatch.setattr(session_manager, "authenticated", True)
    monkeypatch.setattr(session_manager, "perfil_atual", session_manager.perfil_atual)
    await invalidate_response_cache()
    yield falso
    await invalidate_response_cache()


async def chamar(ferramenta: str, **argumentos) -> dict:
    """The text that a client without screens receives."""
    async with Client(mcp) as cliente:
        resposta = await cliente.call_tool(ferramenta, argumentos)
    return json.loads(resposta.content[0].text)
