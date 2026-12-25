"""Read the content of SIGAA Turmas Virtuais (AVA): tópicos de aula, notícias, arquivos, referências,
avaliações, tarefas and questionários.

Turmas are always resolved through 'Todas as Turmas Virtuais' (``/sigaa/portais/discente/turmas.jsf``)
instead of the Portal do Discente card, which shows "Nenhuma turma neste semestre" outside the
enrollment window and made the old notice/activity scans silently return zero items.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from email.message import Message
from pathlib import Path
from typing import Any, Callable, Iterable, Optional
from urllib.parse import unquote

from loguru import logger
from playwright.async_api import Page

from sigaa_mcp.auth import AuthenticationRequiredError, _is_login_screen, ensure_authenticated_portal
from sigaa_mcp.config import settings
from sigaa_mcp.flows.academico import _report
from sigaa_mcp.flows.frequencia import _TODAS_TURMAS_PATH, _abrir_turma_virtual
from sigaa_mcp.flows.turmas import _click_ava_menu_item
from sigaa_mcp.parsers import (
    normalize_text,
    parse_ava_atividades_html,
    parse_ava_noticias_html,
    parse_todas_turmas_html,
)
from sigaa_mcp.parsers_ava import (
    parse_ava_arquivos_html,
    parse_ava_noticia_view_html,
    parse_ava_referencias_html,
    parse_ava_topicos_html,
    parse_ava_ultima_noticia_html,
    ava_secao_vazia,
)
from sigaa_mcp.semestre import Leitura, escolher_semestre
from sigaa_mcp.schemas import (
    SecaoNaoLida,
    ArquivoBaixado,
    ArquivoTurma,
    AtividadePendente,
    AvisoTurma,
    ConteudoTurmaVirtual,
    TurmaHistorica,
)
from sigaa_mcp.session import SigaaSessionManager, session_manager

_PORTAL_PATH = "/sigaa/verPortalDiscente.do"

SECOES_TURMA = ("topicos", "noticias", "arquivos", "referencias", "avaliacoes", "tarefas", "questionarios")
_MENU = {
    "noticias": ("notícias", "noticias"),
    "arquivos": ("arquivos",),
    "referencias": ("referências", "referencias"),
    "avaliacoes": ("avaliações", "avaliacoes"),
    "tarefas": ("tarefas",),
    "questionarios": ("questionários", "questionarios"),
}
_TIPO_ATIVIDADE = {"avaliacoes": "Avaliação", "tarefas": "Tarefa", "questionarios": "Questionário"}


def selecionar_turmas(
    todas: list[TurmaHistorica],
    disciplina: Optional[str] = None,
    semestre: Optional[str] = None,
    leitura: Optional[Leitura] = None,
) -> list[TurmaHistorica]:
    """Pick turmas by discipline/semester.

    - ``semestre`` = 'AAAA.P' → that semester; 'todos' → every semester.
    - no ``semestre`` → most recent semester among the matches (so 'Circuitos' taken 3× → the latest one).
    - ``leitura`` → receives the semester that was really used.
    """
    filtro = normalize_text(disciplina) if disciplina else ""
    candidatas = [
        t
        for t in todas
        if not filtro or filtro in normalize_text(t.disciplina) or filtro == normalize_text(t.codigo)
    ]
    escolha = escolher_semestre(semestre, [t.semestre for t in candidatas])
    if leitura is not None:
        leitura.escolha = escolha
    return [t for t in candidatas if escolha.aceita(t.semestre)]


async def carregar_todas_turmas_unlocked(
    page: Page, session: Optional[SigaaSessionManager] = None
) -> list[TurmaHistorica]:
    """Load 'Todas as Turmas Virtuais'. Caller holds ``session.lock``.

    With an expired session SIGAA answers with the login screen, which has no turma at all: log in
    again once instead of reporting an empty list.
    """
    for tentativa in range(2):
        await page.goto(
            f"{settings.base_url}{_TODAS_TURMAS_PATH}",
            wait_until="domcontentloaded",
            timeout=settings.browser_timeout_ms,
        )
        html = await page.content()
        if not _is_login_screen(page.url, html):
            return parse_todas_turmas_html(html)
        if tentativa == 0:
            page = await ensure_authenticated_portal(session=session)
    raise RuntimeError("O SIGAA voltou para a tela de login ao abrir 'Todas as Turmas Virtuais'.")


async def _ir_para_secao(page: Page, turma: TurmaHistorica, secao: str) -> bool:
    """Click an AVA left-menu entry; False when this turma does not have it.

    Reopen the turma once if its menu is gone or the section does not load; a second failure raises.
    """
    for tentativa in range(2):
        try:
            for kw in _MENU[secao]:
                if await _click_ava_menu_item(page, kw):
                    return True
            if await page.locator("#formMenu").count():
                return False
        except Exception as exc:
            if tentativa:
                raise
            logger.debug(f"Reabrindo a turma para ler '{secao}': {exc}")
        if tentativa == 0 and not await _abrir_turma_virtual(page, turma.front_end_id):
            raise RuntimeError("A turma virtual não reabriu.")
    raise RuntimeError("A página da turma virtual veio sem o menu.")


async def _ler_noticias_unlocked(
    page: Page,
    turma: TurmaHistorica,
    limite: int,
    ler_texto: bool,
    falhou: Callable[[str, str], None],
) -> list[AvisoTurma]:
    noticias = parse_ava_noticias_html(await page.content(), disciplina=turma.disciplina, semestre=turma.semestre)
    noticias = noticias[: max(0, limite)]
    if not ler_texto:
        for n in noticias:
            n.conteudo = ""
        return noticias
    for idx, noticia in enumerate(noticias):
        try:
            if idx > 0 and not await _ir_para_secao(page, turma, "noticias"):
                raise RuntimeError("a lista de notícias não reabriu")
            links = page.locator("table.listing a:has(img[title='Visualizar'])")
            if idx >= await links.count():
                raise RuntimeError("a lista não tem o link 'Visualizar' deste aviso")
            async with page.expect_navigation(wait_until="domcontentloaded", timeout=settings.browser_timeout_ms):
                await links.nth(idx).click()
            html = await page.content()
            if _is_login_screen(page.url, html):
                raise RuntimeError("a sessão do SIGAA expirou")
            titulo, data, texto = parse_ava_noticia_view_html(html)
            noticia.conteudo = texto or noticia.conteudo
            if data:
                noticia.data = data
            if titulo:
                noticia.titulo = titulo
        except AuthenticationRequiredError:
            raise
        except Exception as exc:
            logger.warning(f"Não foi possível abrir a notícia '{noticia.titulo}': {exc}")
            noticia.conteudo = ""  # the list page puts the title here, which would pass for the text
            falhou("noticias", f"Texto de '{noticia.titulo}': {str(exc)[:160]}")
    return noticias


async def ler_turma_unlocked(
    page: Page,
    turma: TurmaHistorica,
    secoes: Iterable[str] = SECOES_TURMA,
    limite_noticias: int = 5,
    ler_texto_noticias: bool = True,
) -> ConteudoTurmaVirtual:
    """Read the requested sections of one turma virtual. Caller holds ``session.lock``."""
    conteudo = ConteudoTurmaVirtual(
        semestre=turma.semestre, codigo=turma.codigo, disciplina=turma.disciplina, turma=turma.turma
    )

    def falhou(secao: str, motivo: str) -> None:
        conteudo.nao_lido.append(SecaoNaoLida(turma=turma.disciplina, secao=secao, motivo=motivo))

    try:
        aberta = await _abrir_turma_virtual(page, turma.front_end_id)
        motivo = "Turma virtual não encontrada em 'Todas as Turmas'."
    except AuthenticationRequiredError:
        raise
    except Exception as exc:
        logger.warning(f"Falha ao abrir a turma virtual de {turma.disciplina}: {exc}")
        aberta, motivo = False, str(exc)[:160]
    if not aberta:
        conteudo.erros.append(motivo)
        falhou("todas", motivo)
        return conteudo

    principal_html = await page.content()
    conteudo.ultima_noticia = parse_ava_ultima_noticia_html(
        principal_html, disciplina=turma.disciplina, semestre=turma.semestre
    )
    secoes = [s for s in secoes if s in SECOES_TURMA]
    if "topicos" in secoes:
        conteudo.topicos = parse_ava_topicos_html(principal_html)
        conteudo.secoes_lidas.append("topicos")

    for secao in secoes:
        if secao == "topicos":
            continue
        try:
            if not await _ir_para_secao(page, turma, secao):
                conteudo.erros.append(f"Seção '{secao}' indisponível nesta turma.")
                continue
            html = await page.content()
            if ava_secao_vazia(html):
                conteudo.secoes_vazias.append(secao)
            if secao == "noticias":
                conteudo.noticias = await _ler_noticias_unlocked(
                    page, turma, limite_noticias, ler_texto_noticias, falhou
                )
            elif secao == "arquivos":
                conteudo.arquivos = parse_ava_arquivos_html(html)
            elif secao == "referencias":
                conteudo.referencias = parse_ava_referencias_html(html)
            else:
                itens = parse_ava_atividades_html(html, disciplina=turma.disciplina, tipo=_TIPO_ATIVIDADE[secao])
                for it in itens:
                    it.semestre = turma.semestre
                setattr(conteudo, secao, itens)
            conteudo.secoes_lidas.append(secao)
        except AuthenticationRequiredError:
            raise
        except Exception as exc:
            logger.warning(f"Falha ao ler '{secao}' de {turma.disciplina}: {exc}")
            conteudo.erros.append(f"{secao}: {str(exc)[:160]}")
            falhou(secao, str(exc)[:160])
    return conteudo


async def ler_turmas_virtuais_flow(
    disciplina: Optional[str] = None,
    semestre: Optional[str] = None,
    secoes: Optional[list[str]] = None,
    limite_noticias: int = 5,
    ler_texto_noticias: bool = True,
    limite_turmas: int = 10,
    ctx: Any = None,
    session: Optional[SigaaSessionManager] = None,
    leitura: Optional[Leitura] = None,
) -> list[ConteudoTurmaVirtual]:
    """Read tópicos, notícias, arquivos, referências, avaliações, tarefas and questionários of turmas virtuais."""
    mgr = session or session_manager
    wanted = [s for s in (secoes or SECOES_TURMA) if s in SECOES_TURMA] or list(SECOES_TURMA)
    async with mgr.lock:
        page = await ensure_authenticated_portal(ctx=ctx, session=mgr)
        selecionadas = selecionar_turmas(await carregar_todas_turmas_unlocked(page), disciplina, semestre)
        leitura = leitura or Leitura()
        # The list is still open: read it again, without a new visit, only to record the semester used.
        selecionar_turmas(parse_todas_turmas_html(await page.content()), disciplina, semestre, leitura)
        limite = max(1, limite_turmas)
        if len(selecionadas) > limite:
            leitura.nao_lido.append(
                SecaoNaoLida(
                    turma=f"{len(selecionadas) - limite} turmas",
                    secao="todas",
                    motivo=f"Limite de {limite} turmas por consulta: filtre por `disciplina` ou `semestre`.",
                )
            )
        selecionadas = selecionadas[:limite]
        resultados: list[ConteudoTurmaVirtual] = []
        for idx, turma in enumerate(selecionadas):
            await _report(ctx, idx + 1, len(selecionadas) + 1, f"Lendo turma virtual {turma.disciplina} ({turma.semestre})...")
            resultados.append(
                await ler_turma_unlocked(
                    page, turma, wanted, limite_noticias=limite_noticias, ler_texto_noticias=ler_texto_noticias
                )
            )
        leitura.nao_lido.extend(n for c in resultados for n in c.nao_lido)
        await page.goto(f"{settings.base_url}{_PORTAL_PATH}", wait_until="domcontentloaded", timeout=settings.browser_timeout_ms)
        return resultados


# ---------------------------------------------------------------------------- download de arquivos
_FORM_JS = """() => {
    const f = document.getElementById('formAva');
    if (!f) return null;
    const data = {};
    for (const el of Array.from(f.elements)) {
        if (!el.name || el.disabled) continue;
        const t = (el.type || '').toLowerCase();
        if (['submit', 'button', 'image', 'file', 'reset'].includes(t)) continue;
        if ((t === 'checkbox' || t === 'radio') && !el.checked) continue;
        data[el.name] = el.value;
    }
    return { action: f.action, data };
}"""
_INVALID_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def nome_arquivo_seguro(nome: str, max_len: int = 150) -> str:
    """Make a file name safe for Windows/Linux file systems while keeping accents."""
    nome = unicodedata.normalize("NFC", nome or "").strip()
    nome = _INVALID_FS_CHARS.sub("_", nome)
    nome = re.sub(r"\s+", " ", nome).strip(" .") or "arquivo"
    if len(nome) > max_len:
        stem, dot, ext = nome.rpartition(".")
        nome = (stem[: max_len - len(ext) - 1] + dot + ext) if dot and len(ext) <= 8 else nome[:max_len]
    return nome


def nome_do_content_disposition(header: str) -> str:
    """Extract the file name from a Content-Disposition header (RFC 6266 and SIGAA's latin-1 quirks)."""
    if not header:
        return ""
    msg = Message()
    msg["content-disposition"] = header
    nome = msg.get_filename() or ""
    if not nome:
        m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)\"?", header, re.I)
        nome = unquote(m.group(1)) if m else ""
    try:  # raw header bytes may arrive decoded as latin-1; recover UTF-8 names when that is what SIGAA sent
        nome = nome.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return nome.strip()


async def _baixar_arquivo_unlocked(page: Page, arquivo: ArquivoTurma) -> tuple[bytes, str]:
    """Replay the 'Baixar Arquivo' JSF command link as a POST that shares the page cookies.

    ``page.request`` leaves the AVA page (and its ViewState) untouched, so every file of the
    listing can be fetched without re-opening the section.
    """
    form = await page.evaluate(_FORM_JS)
    if not form:
        raise RuntimeError("Formulário 'formAva' não encontrado na página de Arquivos.")
    data = dict(form["data"])
    data[arquivo.acao_jsf] = arquivo.acao_jsf
    data["id"] = arquivo.id_arquivo
    resp = await page.request.post(form["action"], form=data, timeout=max(settings.browser_timeout_ms, 120000))
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status} ao baixar '{arquivo.titulo}'.")
    headers = resp.headers
    corpo = await resp.body()
    disposition = headers.get("content-disposition", "")
    if not disposition and "text/html" in headers.get("content-type", ""):
        raise RuntimeError("O SIGAA devolveu uma página HTML em vez do arquivo (sessão expirada ou arquivo removido).")
    return corpo, nome_do_content_disposition(disposition)


def _salvar_arquivo(pasta: Path, nome: str, corpo: bytes, sobrescrever: bool) -> tuple[Path, str]:
    """Write ``corpo`` under ``pasta``; never clobber a different existing file unless asked to."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / nome
    if destino.exists() and not sobrescrever:
        if hashlib.sha256(destino.read_bytes()).hexdigest() == hashlib.sha256(corpo).hexdigest():
            return destino, "existente"
        stem, suffix = destino.stem, destino.suffix
        n = 2
        while destino.exists():
            destino = pasta / f"{stem} ({n}){suffix}"
            n += 1
    destino.write_bytes(corpo)
    return destino, "baixado"


async def baixar_arquivos_turmas_flow(
    disciplina: Optional[str] = None,
    semestre: Optional[str] = None,
    destino: Optional[str] = None,
    filtro_titulo: Optional[str] = None,
    sobrescrever: bool = False,
    limite_turmas: int = 10,
    ctx: Any = None,
    session: Optional[SigaaSessionManager] = None,
) -> list[ArquivoBaixado]:
    """Download every file listed in 'Arquivos' of the selected turmas virtuais.

    Files go to ``<destino>/<semestre>/<nome original>`` (default destino:
    ``DOWNLOAD_PATH/turmas/<disciplina>``) and a ``_manifest_sigaa.json`` with título, tópico and
    sha256 of each file is written next to them.
    """
    mgr = session or session_manager
    base = Path(destino).expanduser() if destino else None
    filtro = normalize_text(filtro_titulo) if filtro_titulo else ""
    resultados: list[ArquivoBaixado] = []
    async with mgr.lock:
        page = await ensure_authenticated_portal(ctx=ctx, session=mgr)
        selecionadas = selecionar_turmas(await carregar_todas_turmas_unlocked(page), disciplina, semestre)
        selecionadas = selecionadas[: max(1, limite_turmas)]
        for t_idx, turma in enumerate(selecionadas):
            await _report(
                ctx, t_idx + 1, len(selecionadas) + 1, f"Baixando arquivos de {turma.disciplina} ({turma.semestre})..."
            )
            raiz = base or settings.download_dir / "turmas" / nome_arquivo_seguro(turma.disciplina)
            pasta = raiz / (turma.semestre or "sem_semestre")
            if not await _abrir_turma_virtual(page, turma.front_end_id) or not await _ir_para_secao(
                page, turma, "arquivos"
            ):
                resultados.append(
                    ArquivoBaixado(
                        semestre=turma.semestre,
                        disciplina=turma.disciplina,
                        titulo="(turma)",
                        status="erro",
                        erro="Seção 'Arquivos' indisponível nesta turma.",
                    )
                )
                continue
            da_turma: list[ArquivoBaixado] = []
            for arq in parse_ava_arquivos_html(await page.content()):
                if filtro and filtro not in normalize_text(f"{arq.titulo} {arq.descricao} {arq.topico}"):
                    continue
                item = ArquivoBaixado(
                    semestre=turma.semestre,
                    disciplina=turma.disciplina,
                    titulo=arq.titulo,
                    topico=arq.topico,
                    id_arquivo=arq.id_arquivo,
                )
                da_turma.append(item)
                if not (arq.id_arquivo and arq.acao_jsf):
                    item.status, item.erro = "erro", "Link de download não encontrado na listagem."
                    continue
                try:
                    corpo, nome = await _baixar_arquivo_unlocked(page, arq)
                    nome = nome_arquivo_seguro(nome or f"{arq.titulo}_{arq.id_arquivo}")
                    caminho, status = _salvar_arquivo(pasta, nome, corpo, sobrescrever)
                    item.nome_arquivo, item.caminho, item.status = caminho.name, str(caminho), status
                    item.tamanho_bytes, item.sha256 = len(corpo), hashlib.sha256(corpo).hexdigest()
                except Exception as exc:
                    logger.warning(f"Falha ao baixar '{arq.titulo}' ({turma.semestre}): {exc}")
                    item.status, item.erro = "erro", str(exc)[:200]
            resultados.extend(da_turma)
            if pasta.exists():
                (pasta / "_manifest_sigaa.json").write_text(
                    json.dumps([r.model_dump(mode="json") for r in da_turma], ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
        await page.goto(
            f"{settings.base_url}{_PORTAL_PATH}", wait_until="domcontentloaded", timeout=settings.browser_timeout_ms
        )
    return resultados


def _dedup(itens: list, key) -> list:
    seen: set = set()
    out = []
    for it in itens:
        k = key(it)
        if k not in seen:
            seen.add(k)
            out.append(it)
    return out


def consolidar_avisos(
    avisos_portal: list[AvisoTurma], conteudos: list[ConteudoTurmaVirtual], filtro: str = ""
) -> list[AvisoTurma]:
    filtro_norm = normalize_text(filtro) if filtro else ""
    avisos = [a for a in avisos_portal if not filtro_norm or filtro_norm in normalize_text(a.disciplina)]
    for c in conteudos:
        avisos.extend(c.noticias)
        if not c.noticias and c.ultima_noticia is not None:
            avisos.append(c.ultima_noticia)
    return _dedup(avisos, lambda a: (normalize_text(a.disciplina), normalize_text(a.titulo), a.data[:10]))


def consolidar_atividades(
    atividades_portal: list[AtividadePendente], conteudos: list[ConteudoTurmaVirtual]
) -> list[AtividadePendente]:
    todas = list(atividades_portal)
    for c in conteudos:
        todas.extend(c.tarefas + c.questionarios + c.avaliacoes)
    return _dedup(todas, lambda a: (normalize_text(a.disciplina), normalize_text(a.tipo), normalize_text(a.titulo)))
