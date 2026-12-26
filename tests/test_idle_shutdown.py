"""Idle shutdown: Chromium must close after BROWSER_IDLE_TIMEOUT_S and relaunch on demand."""

from __future__ import annotations

import asyncio

import pytest

from sigaa_mcp import session
from sigaa_mcp.config import settings
from sigaa_mcp.session import SigaaSessionManager


@pytest.fixture
def short_idle(monkeypatch):
    monkeypatch.setattr(settings, "browser_idle_timeout_s", 0.5)


async def test_browser_closes_when_idle_and_reopens(short_idle):
    mgr = SigaaSessionManager()
    try:
        async with mgr.lock:
            page = await mgr.ensure_browser_page()
            await page.context.add_cookies(
                [{"name": "JSESSIONID", "value": "abc", "url": "https://sigaa.ufpa.br"}]
            )
        assert mgr.browser_running

        await asyncio.sleep(1.2)
        assert not mgr.browser_running
        assert mgr._ram_storage_state is not None

        async with mgr.lock:
            page = await mgr.ensure_browser_page()
            cookies = await page.context.cookies("https://sigaa.ufpa.br")
        assert any(c["name"] == "JSESSIONID" and c["value"] == "abc" for c in cookies)
        assert mgr._ram_storage_state is None
    finally:
        await mgr.close()


async def test_activity_postpones_shutdown(short_idle):
    mgr = SigaaSessionManager()
    try:
        async with mgr.lock:
            await mgr.ensure_browser_page()
        for _ in range(4):
            await asyncio.sleep(0.3)
            async with mgr.lock:
                pass
        assert mgr.browser_running
    finally:
        await mgr.close()


async def test_idle_disabled(monkeypatch):
    monkeypatch.setattr(settings, "browser_idle_timeout_s", 0)
    mgr = SigaaSessionManager()
    try:
        async with mgr.lock:
            await mgr.ensure_browser_page()
        await asyncio.sleep(0.5)
        assert mgr.browser_running
        assert mgr._idle_task is None
    finally:
        await mgr.close()


async def test_close_in_the_middle_of_idle_shutdown_does_not_hang(monkeypatch):
    """The proxy stops the container at the same 300s limit, so close() can arrive mid-shutdown."""
    monkeypatch.setattr(settings, "browser_idle_timeout_s", 0.1)
    mgr = SigaaSessionManager()
    stopping = asyncio.Event()
    async with mgr.lock:
        await mgr.ensure_browser_page()
        real_stop = mgr._playwright.stop

        async def stop():
            stopping.set()
            await real_stop()

        mgr._playwright.stop = stop
    await asyncio.wait_for(stopping.wait(), 10)
    await asyncio.wait_for(mgr.close(), session.CLOSE_STEP_TIMEOUT_S - 0.5)
    assert not mgr.browser_running


async def test_close_gives_up_on_a_step_that_never_answers(monkeypatch):
    monkeypatch.setattr(session, "CLOSE_STEP_TIMEOUT_S", 0.05)
    stopped = []

    class Stuck:
        async def close(self):
            await asyncio.Event().wait()

    class Driver:
        async def stop(self):
            stopped.append(True)

    mgr = SigaaSessionManager()
    mgr._page = mgr._context = mgr._browser = Stuck()
    mgr._playwright = Driver()
    await asyncio.wait_for(mgr.close(), 2)
    assert stopped == [True]
    assert not mgr.browser_running
