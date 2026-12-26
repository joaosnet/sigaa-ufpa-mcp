"""Progress of the diploma: requests for document validation, list of aptos and digital diploma. It only reads.

The page of the requests also has "Cadastrar Nova Solicitação" and, next to each "Visualizar Solicitação", a
"Cancelar Solicitação". The only click of this module is the one on the link that ``_VISUALIZAR`` finds.
"""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any, Optional

from loguru import logger
from playwright.async_api import Locator, Page

from sigaa_mcp import estado
from sigaa_mcp.auth import ensure_authenticated_portal, invoke_portal_menu
from sigaa_mcp.config import settings
from sigaa_mcp.parsers_diploma import (
    parse_aptos_html,
    parse_diploma_digital_html,
    parse_documentos_pedido_html,
    parse_pedidos_diploma_html,
)
from sigaa_mcp.rede import repetir_se_cair
from sigaa_mcp.session import AuthenticationRequiredError, SigaaSessionManager, session_manager

_APTOS = "listaAssinaturasGraduandos.listarD"
_PEDIDOS = "documentoDiplomaDiscenteMBean.inici"
_DIGITAL = "buscaDiplomaDigitalMBean.iniciarBu"
# The link that cancels has another image and asks for confirmation: either one is enough to leave it out.
_VISUALIZAR = "a:not([onclick*='confirm']):has(> img[title='Visualizar Solicitação'])"
_NO_MENU = """(acao) => typeof _cmItemList !== 'undefined'
    && _cmItemList.some(it => Array.isArray(it) && typeof it[2] === 'string' && it[2].includes(acao))"""


async def consultar_diploma_flow(ctx: Any = None, session: Optional[SigaaSessionManager] = None) -> dict:
    """The three parts, one by one: the one that fails goes to ``nao_lido`` and the others are still read."""
    mgr = session or session_manager
    nao_lido: list[dict] = []

    async def tentar(secao: str, leitura: Awaitable[Any], onde: str = "") -> Any:
        try:
            return await leitura
        except AuthenticationRequiredError:
            raise
        except Exception as exc:
            logger.warning(f"Diploma, parte não lida ({secao}): {curto(exc)}")
            nao_lido.append({"secao": secao, "motivo": f"{onde}{curto(exc)}"})
            return None

    async with mgr.lock:
        await ensure_authenticated_portal(ctx=ctx, session=mgr, fresh=True)
        aptos = await tentar("aptos", ler_aptos_unlocked(ctx, mgr))
        pedidos = await tentar("pedidos", ler_pedidos_unlocked(ctx, mgr))
        for pedido in pedidos or []:
            leitura = _ler_documentos(pedido["data"], ctx, mgr)
            pedido["documentos"] = await tentar("documentos", leitura, f"Pedido de {pedido['data']}: ")
        digital = await tentar("diploma_digital", _ler_digital(ctx, mgr))
    return {
        "lido_em": f"{estado.agora():{estado.FORMATO_HORA}}",
        "aptos": aptos,
        "pedidos": pedidos,
        "diploma_digital": digital,
        "nao_lido": nao_lido,
    }


async def ler_aptos_unlocked(ctx: Any = None, session: Optional[SigaaSessionManager] = None) -> dict:
    """Whether the list was published and, then, what the student's own row says. Caller holds ``mgr.lock``."""
    mgr = session or session_manager
    page = await _abrir(_APTOS, ctx, mgr)
    perfil = mgr.perfil_atual
    return _conferida(parse_aptos_html(await page.content(), perfil.matricula, perfil.nome))


async def ler_pedidos_unlocked(ctx: Any = None, session: Optional[SigaaSessionManager] = None) -> list[dict]:
    """Date and status of each request, without opening them. Caller holds ``mgr.lock``."""
    page = await _abrir(_PEDIDOS, ctx, session or session_manager)
    return _conferida(parse_pedidos_diploma_html(await page.content()))


async def _ler_digital(ctx: Any, mgr: SigaaSessionManager) -> dict:
    page = await _abrir(_DIGITAL, ctx, mgr)
    perfil = mgr.perfil_atual
    return _conferida(parse_diploma_digital_html(await page.content(), perfil.matricula, perfil.nome))


@repetir_se_cair
async def _ler_documentos(data: str, ctx: Any, mgr: SigaaSessionManager) -> list[dict]:
    """Documents of one request, opened from the list, which is opened again when the page is another one."""
    page = await mgr.ensure_browser_page()
    if not await _visualizar(page, data).count():
        page = await _abrir(_PEDIDOS, ctx, mgr)
    link = _visualizar(page, data)
    if await link.count() != 1:
        raise RuntimeError("a lista não mostra um link 'Visualizar Solicitação' só deste pedido")
    async with page.expect_navigation(wait_until="domcontentloaded", timeout=settings.browser_timeout_ms):
        await link.click()
    return _conferida(parse_documentos_pedido_html(await page.content()))


def _visualizar(page: Page, data: str) -> Locator:
    return page.locator("table.listagem tr", has_text=data).locator(_VISUALIZAR)


async def _abrir(acao: str, ctx: Any, mgr: SigaaSessionManager) -> Page:
    """Open an item of the menu, which only the portal has."""
    for fresh in (False, True):  # the portal that another item gave back may have come without the menu
        page = await ensure_authenticated_portal(ctx=ctx, session=mgr, fresh=fresh)
        if await page.evaluate(_NO_MENU, acao):  # without the item, invoke_portal_menu waits until its timeout
            await invoke_portal_menu(page, acao, ctx=ctx, session=mgr, wait_network_idle=False)
            return page
    raise RuntimeError("o menu do Portal do Discente veio sem este item")


def _conferida[T](lido: Optional[T]) -> T:
    if lido is None:
        raise RuntimeError("o SIGAA abriu uma página diferente da esperada")
    return lido


def curto(motivo: object) -> str:
    """First line only: the rest of a Playwright error is its call log."""
    return (str(motivo).strip().splitlines() or [type(motivo).__name__])[0][:160]
