"""Parsers for the diploma pages: pedidos de validação de documentos, lista de aptos e diploma digital.

The list "Alunos Aptos a Colar Grau" has the names of other students. Only the row that certainly belongs to the
student leaves this module, and a page that is not the expected one gives None, never an empty answer.
"""

from __future__ import annotations

import re
from typing import Optional

from bs4 import BeautifulSoup, Tag

from sigaa_mcp.parsers import clean_ws, normalize_text

_TITULO_APTOS_RE = re.compile(r"\bAPTOS\b|GRADUANDO|CONCLUINTE|COLAR GRAU|COLACAO DE GRAU")
_NUMERO_LONGO_RE = re.compile(r"\d{8,}")
_CPF_RE = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")


def parse_pedidos_diploma_html(html: str) -> Optional[list[dict]]:
    """Date and status of each request in "Solicitações Encontradas"."""
    pagina, titulo = _abrir(html)
    if "SOLICITACOES DE VALIDACAO DE DOCUMENTOS" not in titulo:
        return None
    return [{"data": _texto(tr("td")[0]), "status": _texto(tr("td")[1])} for tr in _linhas(pagina)]


def parse_documentos_pedido_html(html: str) -> Optional[list[dict]]:
    """Documents of an opened request. The status of each one only exists when the page has a column for it."""
    pagina, titulo = _abrir(html)
    if "SOLICITACAO DE VALIDACAO DE DOCUMENTO" not in titulo:
        return None
    documentos = []
    for tr in _linhas(pagina):
        campos = {normalize_text(rotulo): valor for rotulo, valor in _campos(tr).items()}
        situacao = campos.get("SITUACAO") or campos.get("STATUS")
        documentos.append(
            {"documento": campos.get("DESCRICAO") or _texto(tr.td)} | ({"situacao": situacao} if situacao else {})
        )
    return documentos


def parse_aptos_html(html: str, matricula: str, nome: str) -> Optional[dict]:
    """Before the list is published, SIGAA gives the portal back with a notice that says so."""
    pagina, titulo = _abrir(html)
    avisos = [_texto(a) for a in pagina.select("#painel-erros, ul.erros, ul.warning, ul.info")]
    if avisos := [a for a in avisos if "LISTA TENHA SIDO DIVULGADA" in normalize_text(a)]:
        return {"publicada": False, "aviso": min(avisos, key=len)}  # the panel repeats it with a close button
    linhas = _linhas(pagina)
    if not linhas or not _TITULO_APTOS_RE.search(titulo) or pagina.select_one("#perfil-docente"):
        return None
    dados = _linha_propria(linhas, matricula, nome)
    if dados is None:
        aviso = "A lista foi publicada, mas não achei nela uma linha com a sua matrícula. Confira no SIGAA."
        return {"publicada": True, "na_lista": False, "aviso": aviso}
    return {"publicada": True, "na_lista": True, "dados": dados}


def parse_diploma_digital_html(html: str, matricula: str, nome: str) -> Optional[dict]:
    pagina, titulo = _abrir(html)
    if "DIPLOMAS DIGITAIS" not in titulo:
        return None
    if "NENHUM DIPLOMA DIGITAL" in normalize_text(_texto(pagina)):
        return {"emitido": False}
    linhas = _linhas(pagina)
    if not linhas:
        return None
    dados = _linha_propria(linhas, matricula, nome)
    if dados is None:
        return {"aviso": "A página lista diploma digital, mas sem uma linha que seja certamente sua. Confira no SIGAA."}
    return {"emitido": True, "dados": dados}


def _texto(el: Tag) -> str:
    return clean_ws(el.get_text(" ", strip=True))


def _abrir(html: str) -> tuple[BeautifulSoup, str]:
    """The page and what its headings say, normalized: that is what tells one page from another."""
    pagina = BeautifulSoup(html, "lxml")
    return pagina, normalize_text(" ".join(_texto(t) for t in pagina.select("h2, caption")))


def _linhas(pagina: BeautifulSoup) -> list[Tag]:
    """Data rows of the listings. The box with the student's own name and matrícula is not a listing."""
    return [
        tr
        for tr in pagina.select("table.listagem tr, table[class*='tabelaRelatorio'] tr")
        if len(tr("td", recursive=False)) > 1
        and not tr.table
        and tr.find_parent(["thead", "tbody", "tfoot", "table"]).name in ("tbody", "table")
    ]


def _campos(tr: Tag) -> dict[str, str]:
    """Cells by column name; {} when the header does not name each column, once: two students may share the row."""
    tabela = tr.find_parent("table")
    rotulos = [_texto(c).rstrip(": ") for c in tabela.select("thead td, thead th") or tabela("th")]
    celulas = [_texto(c) for c in tr("td", recursive=False)]
    com_nome = [r for r in rotulos if r]
    if len(rotulos) != len(celulas) or len(set(com_nome)) != len(com_nome):
        return {}
    return {r: c for r, c in zip(rotulos, celulas) if r and c}


def _linha_propria(linhas: list[Tag], matricula: str, nome: str) -> Optional[dict]:
    """What the student's row says besides who the student is; None when no row is certainly the student's.

    The matrícula decides. A list without it goes by the name, unless two rows have the same one.
    """
    proprio = normalize_text(nome)
    achadas = [tr for tr in linhas if matricula and matricula in _NUMERO_LONGO_RE.findall(_texto(tr))]
    if not achadas and proprio:
        com_nome = [tr for tr in linhas if proprio in [normalize_text(_texto(td)) for td in tr("td", recursive=False)]]
        achadas = com_nome if len(com_nome) == 1 and not _NUMERO_LONGO_RE.search(_texto(com_nome[0])) else []
    if not achadas:
        return None
    if set(_NUMERO_LONGO_RE.findall(_texto(achadas[0]))) - {matricula}:
        return {}  # the row also has the number of someone else
    return {
        rotulo: valor
        for rotulo, valor in _campos(achadas[0]).items()
        if not _CPF_RE.search(valor)
        and not (matricula and matricula in valor)
        and not (proprio and proprio in normalize_text(valor))
    }
