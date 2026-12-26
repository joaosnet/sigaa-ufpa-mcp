"""What changed in SIGAA since the last reading, in one pass over grades, class pages and diploma.

Every step is compared with the stored state and saved at once. What SIGAA does not deliver keeps its old
state and goes to ``nao_lido``: a failed reading never looks like "nothing new".
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable, Iterable, Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import partial
from typing import Any, Optional

from loguru import logger
from playwright.async_api import Page

from sigaa_mcp import estado
from sigaa_mcp.auth import _is_login_screen, ensure_authenticated_portal
from sigaa_mcp.config import settings
from sigaa_mcp.flows.academico import _report, ler_boletim_unlocked
from sigaa_mcp.flows.diploma import curto, ler_aptos_unlocked, ler_pedidos_unlocked
from sigaa_mcp.flows.frequencia import _ler_frequencia_unlocked, ler_frequencia_da_turma_aberta
from sigaa_mcp.flows.turma_virtual import _ir_para_secao, carregar_todas_turmas_unlocked, ler_turma_unlocked
from sigaa_mcp.parsers import normalize_text, parse_ava_noticias_html
from sigaa_mcp.parsers_ava import parse_ava_noticia_view_html
from sigaa_mcp.rede import repetir_se_cair
from sigaa_mcp.schemas import ConteudoTurmaVirtual, FrequenciaTurma, NotaDisciplina, SecaoNaoLida, TurmaHistorica
from sigaa_mcp.semestre import TODOS, Leitura, escolher_semestre, normalizar_semestre
from sigaa_mcp.session import AuthenticationRequiredError, SigaaSessionManager, session_manager

LIMITE_S = 240.0
JANELA_PADRAO = timedelta(days=7)
JANELA_MAXIMA = timedelta(days=estado.DIAS_GUARDADOS)
MAX_TEXTO = 1500
_ATIVIDADES = {"tarefas": "tarefa", "questionarios": "questionario", "avaliacoes": "avaliacao"}
SECOES = ("noticias", "arquivos", *_ATIVIDADES)
_CAMPOS_NOTA = {
    "unidade_1": "nota",
    "unidade_2": "nota",
    "unidade_3": "nota",
    "recuperacao": "nota",
    "resultado": "conceito",
    "situacao": "situacao",
    "faltas": "faltas",
}
_FORMATOS_DESDE = ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M")
_DIA_RE = re.compile(r"\d{2}/\d{2}/\d{4}")


async def consultar_novidades_flow(
    semestre: Optional[str] = None,
    desde: Optional[str] = None,
    idade_maxima_min: int = 60,
    incluir_diploma: bool = True,
    ctx: Any = None,
    session: Optional[SigaaSessionManager] = None,
) -> dict:
    """Changes since ``desde``: from the state while it is recent, from SIGAA otherwise."""
    inicio = interpretar_desde(desde)
    pedido = normalizar_semestre(semestre)
    if pedido == TODOS:
        raise ValueError("As novidades são de um semestre por vez: use 'AAAA.P' ou deixe em branco para o mais recente.")
    passada = _Passada(session or session_manager, inicio, incluir_diploma, ctx)
    registro = estado.ler_conta(passada.conta)
    usado = pedido or registro.get("semestre_recente", "")
    ler_semestre = not _recente(registro.get("semestres", {}).get(usado), idade_maxima_min)
    if incluir_diploma and not _recente(registro.get("diploma"), idade_maxima_min):
        passada.falta = [("aptos", ""), ("diploma", "")]
    if not (ler_semestre or passada.falta):
        return _resposta(registro, usado, passada)

    erro, limite = "", asyncio.timeout(LIMITE_S)
    try:
        async with limite, passada.mgr.lock:
            if ler_semestre:
                await passada.ler(pedido)
            if passada.leitura.escolha.inexistente:
                return passada.leitura.resumo() | {"aviso": "O SIGAA não mostra turmas nem notas suas neste semestre."}
            if passada.falta:
                await passada.ler_diploma()
    except AuthenticationRequiredError:
        raise
    except Exception as exc:
        erro = f"passou do limite de {LIMITE_S:.0f} s" if limite.expired() else curto(exc)
        logger.warning(f"Leitura das novidades interrompida: {erro}")
        if passada.semestre or not ler_semestre:
            for secao, turma in passada.falta:
                passada.falhou(secao, erro, turma)
        else:
            passada.leitura.nao_lido.clear()  # nothing was read: ``erro`` says it all

    registro = passada.registro or estado.ler_conta(passada.conta)
    semestres = registro.get("semestres", {})
    usado = passada.semestre or pedido or registro.get("semestre_recente") or max(semestres, default="")
    if usado not in semestres:
        raise RuntimeError(
            f"Ainda não há leitura guardada para responder sem o SIGAA, e não foi possível ler agora: {erro}"
        )
    return _resposta(registro, usado, passada, erro)


def interpretar_desde(valor: Optional[str]) -> datetime:
    """Start of the window, at most 30 days back, which is what the state keeps."""
    agora, texto = estado.agora(), " ".join((valor or "").split())
    if not texto:
        return agora - JANELA_PADRAO
    for formato in _FORMATOS_DESDE:
        try:
            desde = datetime.strptime(texto, formato)
        except ValueError:
            continue
        if desde > agora:
            raise ValueError(f"'desde' está no futuro: {texto}. Em Belém são {agora:%d/%m/%Y %H:%M}.")
        return max(desde, agora - JANELA_MAXIMA)
    raise ValueError(f"Não entendi 'desde' = '{texto}'. Use 'AAAA-MM-DD HH:MM', 'AAAA-MM-DD' ou 'dd/mm/aaaa'.")


def _recente(guardado: Optional[dict], idade_maxima_min: int) -> bool:
    """For a semester or for the diploma: ``lido_em`` only exists after a complete reading of it."""
    lido_em = (guardado or {}).get("lido_em")
    if not lido_em:
        return False
    idade = estado.agora() - datetime.strptime(lido_em, estado.FORMATO_HORA)
    return timedelta(0) <= idade < timedelta(minutes=idade_maxima_min)


def _sem_vazios(campos: dict) -> dict:
    """Blank, '-', '--' and a missing field are the same nothing."""
    return {c: v for c, v in campos.items() if v not in (None, "", "-", "--")}


def _com_chaves(pares: Iterable[tuple[str, dict]]) -> dict[str, dict]:
    """Items by key; a repeated key gets '#2', '#3'... so that no item is lost."""
    itens: dict[str, dict] = {}
    for chave, campos in pares:
        unica, n = chave, 1
        while unica in itens:
            n += 1
            unica = f"{chave}#{n}"
        itens[unica] = _sem_vazios(campos)
    return itens


def _itens(secao: str, lidos: Iterable[Any]) -> dict[str, dict]:
    """Items of a section, in page order, under keys that stay the same from one reading to the next."""
    if secao == "noticias":
        # The hour only shows inside the opened notice, so the key stops at the day. SIGAA lists the newest
        # first: counting from the end, a new notice does not take the key of an older one with the same title.
        pares = [(f"{normalize_text(i.titulo)}|{i.data[:10]}", {"titulo": i.titulo, "data": i.data}) for i in lidos]
        return dict(reversed(_com_chaves(reversed(pares)).items()))
    if secao == "arquivos":
        return _com_chaves(
            (
                i.id_arquivo or f"{normalize_text(i.titulo)}|{normalize_text(i.topico)}",
                {"titulo": i.titulo, "topico": i.topico},
            )
            for i in lidos
        )
    return _com_chaves(
        (
            normalize_text(i.titulo),
            {"titulo": i.titulo, "prazo": i.prazo, "situacao": i.situacao, "concluida": i.concluida},
        )
        for i in lidos
    )


def _codigo(item: NotaDisciplina | TurmaHistorica) -> str:
    return item.codigo or normalize_text(item.disciplina)


def _chave_turma(turma: TurmaHistorica) -> str:
    return f"{_codigo(turma)}/{turma.turma}"


def _ativos(itens: Optional[dict[str, dict]]) -> list[dict]:
    return [i for i in (itens or {}).values() if not i.get("sumiu")]


def _ultimo_dia(texto: Optional[str]) -> Optional[date]:
    dias = []
    for trecho in _DIA_RE.findall(texto or ""):
        with suppress(ValueError):
            dias.append(datetime.strptime(trecho, "%d/%m/%Y").date())
    return max(dias, default=None)


def _na_janela(novidade: dict, desde: datetime) -> bool:
    """Seen after ``desde``; a notice of the first reading must also carry a SIGAA date inside the window."""
    corte = f"{desde:{estado.FORMATO_HORA}}"
    if novidade.get("_texto_em", "") > corte:
        return True  # its text had failed: the notice is news again now that it can be read
    if novidade["visto_em"] <= corte:
        return False
    if not novidade.get("_primeira"):
        return True
    dia = _ultimo_dia(novidade.get("data"))
    return dia is not None and dia >= desde.date()


@dataclass
class _Passada:
    """One pass over SIGAA: what it saved, what it could not read and what is still ahead."""

    mgr: SigaaSessionManager
    desde: datetime
    incluir_diploma: bool
    ctx: Any = None
    primeira: bool = False
    registro: dict = field(default_factory=dict)
    falta: list[tuple[str, str]] = field(default_factory=list)
    leitura: Leitura = field(default_factory=Leitura)
    textos_nao_lidos: list[SecaoNaoLida] = field(default_factory=list)

    @property
    def semestre(self) -> str:
        """Blank until the pages show which semester is being read."""
        return self.leitura.escolha.usado

    @property
    def conta(self) -> str:
        """Known beforehand with a login; a session opened by cookies tells who it is only after the portal."""
        return estado.codigo_conta(self.mgr.username or self.mgr.perfil_atual.matricula, self.mgr.preferred_matricula)

    def falhou(self, secao: str, motivo: str, turma: str = "") -> None:
        self.leitura.nao_lido.append(SecaoNaoLida(turma=turma, secao=secao, motivo=motivo))

    def guardar(self, mudar: Callable[[dict, Callable[..., None]], None]) -> None:
        """Save one step: ``mudar`` receives the account as it is on disk and a function that adds a change."""
        hora = f"{estado.agora():{estado.FORMATO_HORA}}"

        def aplicar(registro: dict) -> None:
            novidades = registro.setdefault("novidades", [])

            def anotar(turma: str, tipo: str, **campos: Any) -> None:
                novidades.append({"turma": turma, "tipo": tipo, "visto_em": hora, "semestre": self.semestre, **campos})

            mudar(registro, anotar)

        self.registro = estado.atualizar_conta(self.conta, aplicar)

    async def ler(self, pedido: str) -> None:
        """Grades, list of turmas and every turma of the semester. Caller holds ``mgr.lock``."""
        page = await ensure_authenticated_portal(ctx=self.ctx, session=self.mgr, fresh=True)
        notas = await self._tentar("notas", ler_boletim_unlocked(page, ctx=self.ctx, session=self.mgr))
        turmas = await self._tentar("turmas", carregar_todas_turmas_unlocked(page, session=self.mgr))
        lidas = [*(notas or []), *(turmas or [])]
        guardados = estado.ler_conta(self.conta).get("semestres", {})
        escolha = escolher_semestre(pedido, [*(i.semestre for i in lidas), *guardados])
        if not lidas or (escolha.inexistente and self.leitura.nao_lido):
            raise RuntimeError(self.leitura.nao_lido[0].motivo)
        if not escolha.usado:
            raise RuntimeError("nenhum semestre reconhecido nas páginas")
        self.leitura.escolha = escolha
        if escolha.inexistente:
            return

        abertas = [t for t in turmas or [] if t.semestre == self.semestre]
        self.falta[:0] = [("todas", t.disciplina) for t in abertas]
        self.guardar(partial(self._guardar_base, escolha.disponiveis[0], notas, turmas))
        for n, turma in enumerate(abertas, 1):
            await _report(self.ctx, n, len(abertas) + 1, f"Lendo {turma.disciplina}...")
            if await self._ler_turma(page, turma):
                self.falta[0] = ("noticias", turma.disciplina)
                await self._ler_textos(page, turma)
            self.falta.pop(0)
        self._concluir()

    async def ler_diploma(self) -> None:
        """List of aptos and status of the requests, which are not opened. Caller holds ``mgr.lock``."""
        await ensure_authenticated_portal(ctx=self.ctx, session=self.mgr, fresh=True)
        aptos = await self._tentar("aptos", ler_aptos_unlocked(self.ctx, self.mgr))
        pedidos = await self._tentar("diploma", ler_pedidos_unlocked(self.ctx, self.mgr), vazio_vale=True)
        self.guardar(partial(self._guardar_diploma, aptos, pedidos))
        self.falta.clear()
        self._concluir()  # again: what the diploma just added is not newer than the reading

    def _concluir(self) -> None:
        """The semester was read and nothing failed: this is the hour that the next ``desde`` starts from."""
        if self.leitura.completa:
            hora = f"{estado.agora():{estado.FORMATO_HORA}}"
            self.guardar(lambda registro, _: registro["semestres"][self.semestre].update(lido_em=hora))

    async def _tentar(self, secao: str, leitura: Awaitable[Any], vazio_vale: bool = False) -> Any:
        """What was read; None when it was not, with the reason in ``nao_lido``."""
        try:
            lido = await leitura
            if not lido and not vazio_vale:
                raise RuntimeError("a página veio sem nenhuma linha")
            return lido
        except AuthenticationRequiredError:
            raise
        except Exception as exc:
            self.falhou(secao, curto(exc))
            return None

    def _guardar_base(
        self,
        recente: str,
        notas: Optional[list[NotaDisciplina]],
        turmas: Optional[list[TurmaHistorica]],
        registro: dict,
        anotar: Callable[..., None],
    ) -> None:
        """Disciplines, grades and list of turmas of the semester."""
        anterior = registro.get("semestre_recente", "")
        novo = "" < anterior < self.semestre
        completo = notas is not None and turmas is not None
        if novo:
            registro["semestre_recente"] = self.semestre
        elif not anterior and completo:
            registro["semestre_recente"] = recente
        sem = registro.setdefault("semestres", {}).setdefault(self.semestre, {})
        self.primeira = "lido_em" not in sem

        nomes = {_codigo(i): i.disciplina for i in [*(notas or []), *(turmas or [])] if i.semestre == self.semestre}
        conhecidas = sem.get("disciplinas", {} if novo else None)
        if conhecidas is not None:
            for codigo, nome in nomes.items():
                if codigo not in conhecidas:
                    anotar(nome, "turma")
        if conhecidas is not None or completo:
            sem["disciplinas"] = {**(conhecidas or {}), **nomes}

        if notas is not None:
            self._guardar_notas(sem, [n for n in notas if n.semestre == self.semestre], nomes, anotar)
        if turmas is not None:
            guardadas = sem.setdefault("turmas", {})
            lidas = {_chave_turma(t): t.disciplina for t in turmas if t.semestre == self.semestre}
            if guardadas and not lidas:
                self.falhou("turmas", "a lista veio sem as turmas deste semestre")
                return
            for chave, nome in lidas.items():
                guardadas.setdefault(chave, {})["disciplina"] = nome
            for chave, t in guardadas.items():
                t["sumiu"] = chave not in lidas

    def _guardar_notas(
        self, sem: dict, notas: list[NotaDisciplina], nomes: dict[str, str], anotar: Callable[..., None]
    ) -> None:
        antigas = sem.get("notas")
        linhas = _com_chaves(
            (_codigo(n), {"disciplina": n.disciplina, **{c: getattr(n, c) for c in _CAMPOS_NOTA}}) for n in notas
        )
        if antigas and not linhas:
            self.falhou("notas", "o boletim veio sem as linhas deste semestre")
            return
        sem["notas"] = {**(antigas or {}), **linhas}
        if antigas is None:
            return
        for codigo, linha in linhas.items():
            antiga = antigas.get(codigo, {"faltas": "0", "situacao": linha.get("situacao")})
            nome = nomes.get(codigo) or linha.get("disciplina", codigo)
            for campo, tipo in _CAMPOS_NOTA.items():
                if antiga.get(campo) != linha.get(campo):
                    extra = {"nota": {"campo": campo}, "faltas": {"fonte": "boletim", "_codigo": codigo}}
                    anotar(nome, tipo, **extra.get(tipo, {}), antes=antiga.get(campo), agora=linha.get(campo))

    async def _ler_turma(self, page: Page, turma: TurmaHistorica) -> bool:
        """Sections and attendance of a turma that is opened once; False when nothing of it was read."""
        lido = await ler_turma_unlocked(page, turma, SECOES, limite_noticias=1000, ler_texto_noticias=False)
        if not lido.secoes_lidas:
            motivo = lido.nao_lido[0].motivo if lido.nao_lido else "a turma abriu sem nenhuma destas seções no menu"
            self.falhou("todas", curto(motivo), turma.disciplina)
            return False
        motivos, freq = {n.secao: curto(n.motivo) for n in lido.nao_lido}, None
        try:
            freq = await _ler_frequencia(page, turma)
        except AuthenticationRequiredError:
            raise
        except Exception as exc:
            motivos["frequencia"] = curto(exc)
        self.guardar(partial(self._guardar_turma, turma, lido, freq, motivos))
        return True

    def _guardar_turma(
        self,
        turma: TurmaHistorica,
        lido: ConteudoTurmaVirtual,
        freq: Optional[FrequenciaTurma],
        motivos: dict[str, str],
        registro: dict,
        anotar: Callable[..., None],
    ) -> None:
        chave = _chave_turma(turma)
        t = registro["semestres"][self.semestre]["turmas"][chave]
        da_turma = partial(anotar, turma.disciplina)
        for secao in SECOES:
            itens = _itens(secao, getattr(lido, secao))
            if not itens and secao not in motivos:
                if secao not in lido.secoes_lidas:
                    if _ativos(t.get(secao)):
                        motivos[secao] = "sumiu do menu da turma"
                elif secao not in lido.secoes_vazias:
                    motivos[secao] = "veio sem itens e sem dizer que está vazia"
            if secao in motivos:
                self.falhou(secao, motivos[secao], turma.disciplina)
            else:
                _guardar_secao(t, chave, secao, itens, da_turma)
        tem = freq is not None and any(
            (freq.faltas, freq.presencas, freq.aulas_ministradas, freq.aulas_carga_horaria)
        )
        if not tem and any(t.get("frequencia", {}).values()):
            motivos.setdefault("frequencia", "veio sem os números que já tinha")
        if "frequencia" in motivos:
            self.falhou("frequencia", motivos["frequencia"], turma.disciplina)
        elif freq is not None:
            _guardar_frequencia(t, freq, _codigo(turma), da_turma)

    async def _ler_textos(self, page: Page, turma: TurmaHistorica) -> None:
        """Open only the notices still without text. One that fails is tried again in the next readings.

        It does not make the reading incomplete: a notice that SIGAA never opens would do so for days.
        """
        daqui = (self.semestre, _chave_turma(turma))
        listados = self.registro["semestres"][self.semestre]["turmas"][daqui[1]].get("noticias", {})
        # A routine asks for the last hours only, and a text that failed is older than that.
        desde = min(self.desde, estado.agora() - JANELA_PADRAO)
        pendentes = [
            n
            for n in self.registro["novidades"]
            if n.get("texto_nao_lido") and (n["semestre"], n["_turma"]) == daqui and _na_janela(n, desde)
        ]
        for aviso in pendentes:
            if listados[aviso["_chave"]].get("sumiu"):
                continue
            try:
                lido = await _abrir_aviso(page, turma, aviso)
            except AuthenticationRequiredError:
                raise
            except Exception as exc:
                motivo = f"Texto de '{aviso['titulo']}': {curto(exc)}"
                self.textos_nao_lidos.append(SecaoNaoLida(turma=turma.disciplina, secao="noticias", motivo=motivo))
                lido = None
            self.guardar(partial(_guardar_texto, aviso, lido))

    def _guardar_diploma(
        self, aptos: Optional[dict], pedidos: Optional[list[dict]], registro: dict, anotar: Callable[..., None]
    ) -> None:
        """Kept apart from the semesters, which end before the diploma is out."""
        diploma = registro.setdefault("diploma", {})
        if aptos is not None:
            antes, agora = diploma.get("aptos"), {c: v for c, v in aptos.items() if c != "aviso"}
            diploma["aptos"] = agora
            if antes is not None and agora["publicada"] and agora != antes:
                anotar("", "aptos", semestre="", **aptos)
        if pedidos is not None:
            antes, agora = diploma.get("pedidos"), _com_chaves((p["data"], {"status": p["status"]}) for p in pedidos)
            if antes and not agora:
                self.falhou("diploma", "a lista de pedidos veio vazia, mas já tinha pedidos")
                return
            diploma["pedidos"] = agora
            for data, pedido in agora.items():
                antigo = (antes or {}).get(data)
                if antes is not None and antigo != pedido:
                    status = (antigo or {}).get("status")
                    anotar("", "diploma", semestre="", pedido=data, antes=status, agora=pedido.get("status"))
        if aptos is not None and pedidos is not None:
            diploma["lido_em"] = f"{estado.agora():{estado.FORMATO_HORA}}"


def _guardar_secao(
    t: dict, chave_turma: str, secao: str, itens: dict[str, dict], anotar: Callable[..., None]
) -> None:
    """Replace a section, noting what is new or changed; an item that is gone only gets a mark."""
    conhecidos = t.get(secao)
    t[secao] = itens | {c: {**i, "sumiu": True} for c, i in (conhecidos or {}).items() if c not in itens}
    for chave, item in itens.items():
        antigo = (conhecidos or {}).get(chave)
        if secao == "noticias":
            # SIGAA dates the notices, so the recent ones are news even in the first reading; files have no date.
            dia = _ultimo_dia(item.get("data"))
            recente = dia is not None and dia >= (estado.agora() - JANELA_MAXIMA).date()
            if antigo is None and (conhecidos is not None or recente):
                primeira = {"_primeira": True} if conhecidos is None else {}
                anotar("aviso", **item, texto_nao_lido=True, _turma=chave_turma, _chave=chave, **primeira)
        elif conhecidos is None:
            continue
        elif antigo is None:
            anotar(_ATIVIDADES.get(secao, "arquivo"), **{c: v for c, v in item.items() if c != "concluida"})
        elif secao in _ATIVIDADES:
            for campo in ("prazo", "situacao"):
                antes, agora = antigo.get(campo), item.get(campo)
                if antes != agora:
                    anotar(_ATIVIDADES[secao], titulo=item.get("titulo"), campo=campo, antes=antes, agora=agora)


def _guardar_frequencia(t: dict, freq: FrequenciaTurma, codigo: str, anotar: Callable[..., None]) -> None:
    antes = t.get("frequencia")
    agora = {"faltas": freq.faltas, "presencas": freq.presencas, "aulas": freq.aulas_ministradas}
    if freq.aulas_carga_horaria:
        agora["restantes"] = freq.faltas_restantes
    t["frequencia"] = agora
    if antes is None:
        return
    if agora["faltas"] != antes["faltas"]:
        anotar("faltas", antes=antes["faltas"], agora=agora["faltas"], restantes=agora.get("restantes"), _codigo=codigo)
    elif (agora["presencas"], agora["aulas"]) != (antes["presencas"], antes["aulas"]):
        texto = "{presencas} presenças em {aulas} aulas"
        anotar("frequencia", antes=texto.format(**antes), agora=texto.format(**agora))


def _guardar_texto(aviso: dict, lido: Optional[dict], registro: dict, _anotar: Callable[..., None]) -> None:
    """Text of a notice, or the mark that it could not be read (``lido`` is None)."""
    for n in registro["novidades"]:
        if any(n.get(c) != aviso[c] for c in ("semestre", "_turma", "_chave")):
            continue
        if lido is None:
            n["_texto_falhou"] = True
            continue
        n.pop("texto_nao_lido", None)
        if n.pop("_texto_falhou", False):
            n["_texto_em"] = f"{estado.agora():{estado.FORMATO_HORA}}"
        n.update(lido)


async def _ler_frequencia(page: Page, turma: TurmaHistorica) -> Optional[FrequenciaTurma]:
    """From the page still open; when it does not answer, the turma is opened again, as for the other sections."""
    try:
        freq = await ler_frequencia_da_turma_aberta(page)
        if freq is not None or await page.locator("#formMenu").count():
            return freq
    except Exception as exc:
        logger.debug(f"Reabrindo a turma para ler a frequência: {exc}")
    return await _ler_frequencia_unlocked(page, turma)


@repetir_se_cair
async def _abrir_aviso(page: Page, turma: TurmaHistorica, aviso: dict) -> dict:
    if not await _ir_para_secao(page, turma, "noticias"):
        raise RuntimeError("a turma está sem o item Notícias no menu")
    chaves = list(_itens("noticias", parse_ava_noticias_html(await page.content(), disciplina=turma.disciplina)))
    links = page.locator("table.listing a:has(img[title='Visualizar'])")
    if aviso["_chave"] not in chaves or await links.count() < len(chaves):
        raise RuntimeError("aviso sem link para abrir")
    async with page.expect_navigation(wait_until="domcontentloaded", timeout=settings.browser_timeout_ms):
        await links.nth(chaves.index(aviso["_chave"])).click()
    html = await page.content()
    if _is_login_screen(page.url, html):
        raise RuntimeError("a sessão do SIGAA expirou")
    titulo, data, texto = parse_ava_noticia_view_html(html)
    if not (titulo or texto):
        raise RuntimeError("a página do aviso veio sem título e sem texto")
    if titulo and not normalize_text(titulo).startswith(normalize_text(aviso["titulo"]).rstrip(" .")):
        raise RuntimeError("o SIGAA abriu outro aviso")
    if len(texto) > MAX_TEXTO:
        texto = f"{texto[:MAX_TEXTO].rstrip()}… [cortado, {len(texto)} caracteres]"
    return _sem_vazios({"data": data or aviso.get("data"), "texto": texto})


def _pendencias(turmas: Iterable[dict]) -> list[dict]:
    """Open activities by deadline; the ones without a date go last."""
    hoje, abertas = estado.agora().date(), []
    for t in turmas:
        for secao, tipo in _ATIVIDADES.items():
            for item in _ativos(t.get(secao)):
                dia = _ultimo_dia(item.get("prazo"))
                if not item.get("concluida") and (dia is None or dia >= hoje):
                    pendencia = {
                        "turma": t["disciplina"],
                        "tipo": tipo,
                        "titulo": item.get("titulo"),
                        "prazo": item.get("prazo"),
                    }
                    abertas.append((dia or date.max, pendencia))
    return [p for _, p in sorted(abertas, key=lambda par: par[0])]


def _sem_copias(novidades: Iterable[dict]) -> Iterator[dict]:
    """A notice posted twice on the same day with the same words is told once."""
    vistos = set()
    for n in novidades:
        if n["tipo"] == "aviso" and n.get("texto"):
            aviso = (n["_turma"], normalize_text(n["titulo"]), n.get("data", "")[:10], n["texto"])
            if aviso in vistos:
                continue
            vistos.add(aviso)
        yield n


def _resposta(registro: dict, semestre: str, passada: _Passada, erro: str = "") -> dict:
    sem = registro["semestres"][semestre]
    turmas = _ativos(sem.get("turmas"))
    daqui = (semestre, "") if passada.incluir_diploma else (semestre,)  # the diploma has no semester
    guardadas = [n for n in registro.get("novidades", []) if n["semestre"] in daqui]
    # The grades report repeats, sometimes days later, the absences the attendance page already showed.
    faltas = {(n["_codigo"], str(n["agora"])) for n in guardadas if n["tipo"] == "faltas" and "fonte" not in n}
    novidades = [
        {c: v for c, v in n.items() if c != "semestre" and not c.startswith("_")}
        for n in _sem_copias(sorted(guardadas, key=lambda n: n["visto_em"], reverse=True))
        if _na_janela(n, passada.desde) and not ("fonte" in n and (n["_codigo"], n["agora"]) in faltas)
    ]
    resposta: dict = {
        "lido_em": sem.get("lido_em"),
        "desde": f"{passada.desde:{estado.FORMATO_HORA}}",
        "semestre": semestre,
    }
    if passada.primeira:
        resposta["primeira_leitura"] = True
        resposta["contagens"] = {"disciplinas": len(sem.get("disciplinas", {}))} | {
            secao: sum(len(_ativos(t.get(secao))) for t in turmas) for secao in SECOES
        }
    return resposta | {
        "total_novidades": len(novidades),
        "novidades": novidades,
        "pendencias": _pendencias(turmas),
        "nao_lido": [n.model_dump() for n in (*passada.leitura.nao_lido, *passada.textos_nao_lidos)],
        "erro": erro,
    }
