"""Invented pages of the diploma, with the structure of the real ones, for the simulated SIGAA and for Chromium.

In ``SigaaNoChromium.acoes`` goes everything that the pages send to SIGAA, so a click on "Cancelar Solicitação"
or on "Cadastrar Nova Solicitação" cannot go unnoticed.
"""

from __future__ import annotations

from urllib.parse import parse_qsl

from playwright.async_api import Dialog, Route

from sigaa_mcp.flows import diploma
from sigaa_mcp.session import SigaaSessionManager
from tests.sigaa_falso import SigaaFalso

NOME, MATRICULA, CPF = "ALUNO DE EXEMPLO", "203000000001", "000.000.000-00"
OUTRO_NOME, OUTRA_MATRICULA = "OUTRA PESSOA INVENTADA", "203000000002"
AVISO_APTOS = (
    "Apenas é possível acessar a funcionalidade caso a lista tenha sido divulgada/enviada pelo órgão responsável."
)
PEDIDO = ("02/03/2030 às 09:15", "AGUARDANDO ANÁLISE")
MENU = {diploma._APTOS: "aptos", diploma._PEDIDOS: "pedidos", diploma._DIGITAL: "digital"}

_IDENTIFICACAO = (
    f"<tr><th>Matrícula:</th><td>{MATRICULA}</td></tr><tr><th>Nome:</th><td>{NOME}</td></tr>"
    f"<tr><th>CPF:</th><td>{CPF}</td></tr><tr><th>Curso:</th><td>CURSO DE EXEMPLO</td></tr>"
)
_ICONE = "<img src='data:image/gif;base64,R0lGODlhAQABAAAAACwAAAAAAQABAAA=' width='16' height='16' title='{}'>"
_JSF = """<script>function jsfcljs(form, campos) {
    for (const nome in campos) {
        const campo = document.createElement('input');
        [campo.type, campo.name, campo.value] = ['hidden', nome, campos[nome]];
        form.appendChild(campo);
    }
    form.submit();
}</script>"""


def portal(avisos: str = "", menu: tuple[str, ...] = tuple(MENU)) -> str:
    itens = ",".join(f"[null,'Item','menu:A]#{{{acao}}}','menu:form_menu_discente']" for acao in menu)
    return (
        f"{avisos}<div id='info-usuario'><p class='usuario'><span>{NOME}</span></p></div>"
        f"<div id='perfil-docente'><table><tr><td>Matrícula:</td><td>{MATRICULA}</td></tr></table></div>"
        "<form id='menu:form_menu_discente' name='menu:form_menu_discente' method='post' action='/sigaa/portal.jsf'>"
        f"<input type='hidden' name='jscook_action'></form><script>var _cmItemList = [{itens}];</script>"
    )


def aptos_nao_publicada() -> str:
    """The portal again, with the notice twice."""
    return portal(
        f"<div id='painel-erros'><ul class='erros'><li>{AVISO_APTOS}</li></ul><a href='#'>(x) fechar mensagens</a></div>"
        f"<ul class='erros'><li>{AVISO_APTOS}</li></ul>"
    )


def aptos(colunas: tuple[str, ...], *linhas: tuple[str, ...]) -> str:
    """Nobody has seen the published list yet: this one follows the other listings of SIGAA."""
    return _pagina("Alunos Aptos a Colar Grau", _listagem("Alunos Encontrados", colunas, linhas))


def pedidos(*linhas: tuple[str, str], icones: tuple[str, ...] = ("Visualizar", "Cancelar")) -> str:
    com_icones = [(*linha, "".join(_link(icone, n) for icone in icones)) for n, linha in enumerate(linhas, 1)]
    return _pagina(
        "Solicitações de Validação de Documentos para Registro de Diploma",
        f"{_JSF}<form id='pedidos' method='post' action='/sigaa/pedidos.jsf'>"
        f"<table class='visualizacao'><tr><td><table class='subFormulario dados_discente'>{_IDENTIFICACAO}</table>"
        f"</td></tr></table><div class='infoAltRem'>{_link('Cadastrar Nova')}: Cadastrar Nova Solicitação</div>"
        f"{_listagem('Solicitações Encontradas', ('Data da Solicitação', 'Situação', ''), com_icones)}</form>",
    )


def documentos(*linhas: tuple[str, ...], colunas: tuple[str, ...] = ("Descrição", "")) -> str:
    abrir = "<a title='Visualizar Documento' href='/sigaa/verArquivo?idArquivo=1&key=chave-secreta'><img></a>"
    return _pagina(
        "Solicitação de Validação de Documento para Registro de Diploma",
        "<table class='visualizacao'><caption>Dados da Solicitação de Validação de Documentos para Registro de "
        f"Diploma</caption>{_IDENTIFICACAO}<tr><th>Data da Solicitação:</th><td>02/03/2030</td></tr></table>"
        "<table class='visualizacao'><tr><td class='subFormulario'>Documentos</td></tr><tr><td>"
        f"{_listagem('', colunas, [(*linha, abrir) for linha in linhas])}</td></tr></table>",
    )


def digital(*linhas: tuple[str, ...], colunas: tuple[str, ...] = ()) -> str:
    vazia = "<tr><td>Nenhum diploma digital encontrado.</td></tr>"
    return _pagina(
        "Registros de Diplomas Digitais Emitidos pela Instituição",
        _listagem("Diploma Digital Válido", colunas, linhas)
        if linhas
        else f"<table class='listagem'><caption>Diploma Digital Válido</caption>{vazia}</table>",
    )


def _pagina(titulo: str, corpo: str) -> str:
    return f"<div id='conteudo'><h2>Portal do Discente > {titulo}</h2>{corpo}</div>"


def _listagem(legenda: str, colunas: tuple[str, ...], linhas) -> str:
    corpo = "".join(f"<tr class='linhaPar'>{''.join(f'<td>{c}</td>' for c in linha)}</tr>" for linha in linhas)
    return (
        f"<table class='listagem'>{f'<caption>{legenda}</caption>' if legenda else ''}"
        f"<thead><tr>{''.join(f'<td>{c}</td>' for c in colunas)}</tr></thead><tbody>{corpo}</tbody></table>"
    )


def _link(acao: str, n: int = 0) -> str:
    """The links of a request are siblings, and only the one that cancels asks for confirmation."""
    enviar = f"jsfcljs(document.getElementById('pedidos'),{{'acao':'{acao}','id':'{n}'}},'');"
    if acao == "Cancelar":
        enviar = f"var a=function(){{return confirm('Deseja confirmar a operação?');}};if(a()){{{enviar}}}"
    return f"""<a href="#" onclick="{enviar}return false">{_ICONE.format(f'{acao} Solicitação')}</a>"""


def paginas() -> dict[str, str]:
    """What the student sees today: one request, no list of aptos and no digital diploma."""
    return {
        "portal": portal(),
        "aptos": aptos_nao_publicada(),
        "pedidos": pedidos(PEDIDO),
        "Visualizar": documentos(("RG",), ("Título de Eleitor",)),
        "digital": digital(),
    }


def com_diploma(falso: SigaaFalso) -> dict[str, str]:
    """Put the diploma in the menu of the simulated SIGAA; a test may change the pages it returns."""
    telas, abrir_menu, conteudo = paginas(), falso.evaluate, falso.content

    async def evaluate(js: str, acao: str) -> bool | None:
        if js == diploma._NO_MENU:
            return True
        return falso.abrir(MENU[acao]) if acao in MENU else await abrir_menu(js, acao)

    async def content() -> str:
        return telas.get(falso.tela) or await conteudo()

    falso.evaluate, falso.content = evaluate, content
    return telas


class SigaaNoChromium:
    """The same pages in a real browser, where a click does what the page says."""

    def __init__(self, mgr: SigaaSessionManager) -> None:
        self.mgr = mgr
        self.paginas = paginas()
        self.recusas: dict[str, int] = {}
        self.acoes: list[str] = []
        self.confirmacoes: list[str] = []

    async def responder(self, route: Route) -> None:
        enviado = dict(parse_qsl(route.request.post_data or ""))
        tela = enviado.get("acao") or next(
            (tela for acao, tela in MENU.items() if acao in enviado.get("jscook_action", "")), "portal"
        )
        self.acoes.append(f"{tela} {enviado['id']}" if "id" in enviado else tela)
        if self.recusas.get(tela):
            self.recusas[tela] -= 1
            await route.abort("connectionrefused")
        else:
            await route.fulfill(content_type="text/html; charset=utf-8", body=self.paginas.get(tela, "outra página"))

    async def confirmar(self, dialogo: Dialog) -> None:
        self.confirmacoes.append(dialogo.message)
        await dialogo.accept()
