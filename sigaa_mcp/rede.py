"""SIGAA refuses or drops a connection now and then: repeat the reading step instead of failing the tool."""

from __future__ import annotations

import asyncio
import functools
import re
from collections.abc import Awaitable, Callable

from loguru import logger
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from sigaa_mcp.config import settings

# Chromium's names for "the server did not answer"; the last one is a page opened too soon after a failure.
# A page that is only slow (Playwright's own timeout) is not here: repeating it would multiply a long wait.
_SEM_RESPOSTA = re.compile(
    r"net::ERR_(?:CONNECTION_\w+|TIMED_OUT|EMPTY_RESPONSE|NAME_NOT_RESOLVED|ADDRESS_UNREACHABLE"
    r"|NETWORK_CHANGED|INTERNET_DISCONNECTED)|chrome-error:"
)
_ESPERAS_S = (1, 3)


def repetir_se_cair[**P, T](passo: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Run ``passo`` again after 1 s and after 3 s when the connection fails.

    Only for steps that read and that find their way from any page: a failed navigation leaves Chromium on
    an error page.
    """

    @functools.wraps(passo)
    async def com_novas_tentativas(*args: P.args, **kwargs: P.kwargs) -> T:
        for espera in (*_ESPERAS_S, None):
            try:
                return await passo(*args, **kwargs)
            except PlaywrightError as exc:
                falha = _SEM_RESPOSTA.search(str(exc))
                if falha is None:
                    raise
                if espera is None:
                    # Not a PlaywrightError, so that an outer step does not repeat it all again: 3 tries, never 9.
                    raise RuntimeError(
                        f"O SIGAA não respondeu em {len(_ESPERAS_S) + 1} tentativas ({falha[0]}). "
                        "Tente de novo em alguns minutos."
                    ) from exc
                logger.warning(f"Conexão com o SIGAA falhou ({falha[0]}); nova tentativa em {espera} s.")
                await asyncio.sleep(espera)

    return com_novas_tentativas


@repetir_se_cair
async def abrir_pagina(page: Page, caminho: str) -> None:
    """Open a SIGAA address and wait for its HTML, which is complete at 'domcontentloaded'."""
    await page.goto(
        f"{settings.base_url}{caminho}", wait_until="domcontentloaded", timeout=settings.browser_timeout_ms
    )
