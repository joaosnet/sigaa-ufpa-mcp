"""One semester rule for every reading: what was asked, what was used and what SIGAA has."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from sigaa_mcp.schemas import SecaoNaoLida

TODOS = "todos"
_SINONIMOS_TODOS = {"todos", "todas", "tudo", "all", "*"}
_SEMESTRE_RE = re.compile(r"^(\d{4})\D{0,3}(\d)$")


def normalizar_semestre(valor: Optional[str]) -> str:
    """'2026/4', '2026-4' or '2026 4' → '2026.4'; any word for "all" → 'todos'; blank → ''."""
    texto = " ".join((valor or "").split())
    if texto.casefold() in _SINONIMOS_TODOS:
        return TODOS
    m = _SEMESTRE_RE.match(texto)
    return f"{m.group(1)}.{m.group(2)}" if m else texto


@dataclass(frozen=True)
class EscolhaSemestre:
    """``usado`` is blank only when nothing was asked and SIGAA shows no semester."""

    pedido: str = ""
    usado: str = ""
    disponiveis: tuple[str, ...] = ()

    @property
    def todos(self) -> bool:
        return self.usado == TODOS

    @property
    def inexistente(self) -> bool:
        """A specific semester was asked and SIGAA does not have it."""
        return bool(self.pedido) and not self.todos and self.pedido not in self.disponiveis

    def aceita(self, semestre: str) -> bool:
        return self.todos or semestre == self.usado

    def resumo(self) -> dict:
        """Fields for the answer: the semester used and, when the asked one does not exist, the ones that do."""
        dados: dict = {"semestre": self.usado or "não informado"}
        if self.inexistente:
            dados["semestres_disponiveis"] = list(self.disponiveis)
        return dados


@dataclass
class Leitura:
    """Optional side channel of a flow, which returns only the list: how that list was read."""

    escolha: EscolhaSemestre = EscolhaSemestre()
    nao_lido: list[SecaoNaoLida] = field(default_factory=list)

    @property
    def completa(self) -> bool:
        """Some turma was found and nothing failed, so an empty list really means "nothing there"."""
        return bool(self.escolha.disponiveis) and not self.escolha.inexistente and not self.nao_lido

    def resumo(self) -> dict:
        """Fields for the answer. The text drops an empty ``nao_lido``."""
        return {**self.escolha.resumo(), "nao_lido": [n.model_dump() for n in self.nao_lido]}


def escolher_semestre(pedido: Optional[str], disponiveis: Iterable[str]) -> EscolhaSemestre:
    """Nothing asked → the most recent semester; 'todos' → every one; otherwise the one asked."""
    alvo = normalizar_semestre(pedido)
    lista = tuple(sorted({s for s in disponiveis if _SEMESTRE_RE.match(s or "")}, reverse=True))
    return EscolhaSemestre(pedido=alvo, usado=alvo or (lista[0] if lista else ""), disponiveis=lista)
