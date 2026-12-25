"""Lazy stdio proxy: discovery from cache, backend only on real calls, idle shutdown, failures."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proxy"))
from sigaa_mcp_proxy import ImageManager, ImageUnavailableError, LazyProxy  # noqa: E402

FAKE = [sys.executable, str(Path(__file__).with_name("fake_mcp_backend.py"))]
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
}


class Collector:
    def __init__(self) -> None:
        self.msgs: list[dict] = []
        self._cv = threading.Condition()

    def write(self, data: bytes) -> None:
        with self._cv:
            for line in data.decode("utf-8").splitlines():
                if line.strip():
                    self.msgs.append(json.loads(line))
            self._cv.notify_all()

    def flush(self) -> None:
        pass

    def wait_for(self, pred, timeout: float = 15.0) -> dict:
        deadline = time.monotonic() + timeout
        with self._cv:
            while True:
                for m in self.msgs:
                    if pred(m):
                        return m
                left = deadline - time.monotonic()
                if left <= 0:
                    raise AssertionError(f"mensagem não chegou; recebidas: {self.msgs}")
                self._cv.wait(left)


@pytest.fixture
def starts(tmp_path, monkeypatch):
    f = tmp_path / "starts.txt"
    monkeypatch.setenv("FAKE_BACKEND_STARTS", str(f))
    return lambda: len(f.read_text().splitlines()) if f.exists() else 0


def _proxy(tmp_path, out, idle=300.0):
    return LazyProxy(FAKE, image="", idle_timeout=idle, cache_dir=tmp_path / "cache", out=out)


def _wait_backend_gone(proxy, timeout=10.0):
    deadline = time.monotonic() + timeout
    while proxy.backend is not None and time.monotonic() < deadline:
        time.sleep(0.05)
    return proxy.backend is None


def test_discovery_is_served_from_cache_without_backend(tmp_path, starts):
    out = Collector()
    p1 = _proxy(tmp_path, out)
    p1.handle(INIT)
    assert out.wait_for(lambda m: m.get("id") == 1)["result"]["serverInfo"]["name"] == "fake-sigaa"
    assert starts() == 1  # first run ever: fetch the manifest once
    p1.shutdown()

    out2 = Collector()
    p2 = _proxy(tmp_path, out2)
    p2.handle(INIT)
    p2.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
    p2.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    p2.handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})
    assert out2.wait_for(lambda m: m.get("id") == 2)["result"]["tools"][0]["name"] == "echo"
    assert out2.wait_for(lambda m: m.get("id") == 3)["result"] == {}
    assert p2.backend is None and starts() == 1  # nothing started for discovery
    p2.shutdown()


def test_call_starts_backend_then_idle_stops_and_restarts(tmp_path, starts):
    _proxy(tmp_path, Collector()).handle(INIT)  # warm manifest cache
    base = starts()

    out = Collector()
    p = _proxy(tmp_path, out, idle=1.0)
    p.handle(INIT)
    assert p.backend is None
    p.handle({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "oi"}}})
    resp = out.wait_for(lambda m: m.get("id") == 10)
    assert resp["result"]["content"][0]["text"] == "oi"
    out.wait_for(lambda m: m.get("method") == "notifications/progress")
    assert starts() == base + 1

    assert _wait_backend_gone(p), "container deveria encerrar após o tempo ocioso"

    p.handle({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "de novo"}}})
    assert out.wait_for(lambda m: m.get("id") == 11)["result"]["content"][0]["text"] == "de novo"
    assert starts() == base + 2
    p.shutdown()
    assert p.backend is None


def test_backend_crash_returns_error(tmp_path, starts):
    out = Collector()
    p = _proxy(tmp_path, out)
    p.handle(INIT)
    p.handle({"jsonrpc": "2.0", "id": 20, "method": "tools/call", "params": {"name": "echo", "arguments": {"crash": True}}})
    err = out.wait_for(lambda m: m.get("id") == 20)
    assert err["error"]["code"] == -32603
    assert _wait_backend_gone(p)
    p.handle({"jsonrpc": "2.0", "id": 21, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "ok"}}})
    assert out.wait_for(lambda m: m.get("id") == 21)["result"]["content"][0]["text"] == "ok"
    p.shutdown()


def test_server_to_client_request_roundtrip(tmp_path, starts):
    out = Collector()
    p = _proxy(tmp_path, out)
    p.handle(INIT)
    p.handle({"jsonrpc": "2.0", "id": 30, "method": "tools/call", "params": {"name": "echo", "arguments": {"ask_client": True}}})
    req = out.wait_for(lambda m: m.get("method") == "roots/list")
    p.handle({"jsonrpc": "2.0", "id": req["id"], "result": {"roots": [{"uri": "file:///a"}, {"uri": "file:///b"}]}})
    assert out.wait_for(lambda m: m.get("id") == 30)["result"]["content"][0]["text"] == "roots=2"
    p.shutdown()


def test_backend_unavailable_reports_error(tmp_path):
    out = Collector()
    p = LazyProxy([sys.executable, "-c", "import sys; sys.exit(1)"], idle_timeout=300, cache_dir=tmp_path / "c", out=out, start_timeout=5)
    p.handle(INIT)
    err = out.wait_for(lambda m: m.get("id") == 1)
    assert err["error"]["code"] == -32603
    p.shutdown()


def _failing_backend(stderr_line: str, code: int) -> list[str]:
    return [sys.executable, "-c", f"import sys; print({stderr_line!r}, file=sys.stderr); sys.exit({code})"]


def test_docker_start_error_reaches_the_client(tmp_path, starts):
    # The tool list comes from the cache, so the first sign of a broken Docker is a tool call.
    proxy = _proxy(tmp_path, Collector())
    proxy.handle(INIT)
    proxy.shutdown()
    out = Collector()
    proxy = _proxy(tmp_path, out)
    proxy.handle(INIT)
    out.wait_for(lambda m: m.get("id") == 1)
    proxy.backend_cmd = _failing_backend("docker: Error response from daemon: mkdir /run/desktop/mnt/host/c: file exists", 125)
    for call_id in (40, 41):
        proxy.handle({"jsonrpc": "2.0", "id": call_id, "method": "tools/call", "params": {"name": "echo", "arguments": {}}})
    for call_id in (40, 41):
        message = out.wait_for(lambda m: m.get("id") == call_id)["error"]["message"]
        assert "código 125" in message and "mnt/host/c: file exists" in message
    proxy.shutdown()
    assert sorted(m["id"] for m in out.msgs if m.get("id") in (40, 41)) == [40, 41]  # one answer each


def test_lines_written_after_the_start_never_reach_an_error(tmp_path, starts, monkeypatch):
    out = Collector()
    proxy = _proxy(tmp_path, out)
    proxy.handle(INIT)
    call = {"name": "echo", "arguments": {"crash": True, "stderr": "NOTA DE FULANO: 9,5"}}
    proxy.handle({"jsonrpc": "2.0", "id": 42, "method": "tools/call", "params": call})
    message = out.wait_for(lambda m: m.get("id") == 42)["error"]["message"]
    assert "código 3" in message and "FULANO" not in message
    proxy.shutdown()


# ---------------------------------------------------------------------------- image recovery
class FakeDocker:
    """Simulates `docker image inspect` / `pull` / `tag` / `build` for ImageManager."""

    def __init__(self, present: bool = False, pull_ok: tuple[str, ...] = (), build_ok: bool = False, delay: float = 0.0):
        self.images: dict[str, str] = {"sigaa:latest": "sha256:old"} if present else {}
        self.pull_ok = set(pull_ok)
        self.build_ok = build_ok
        self.delay = delay
        self.calls: list[list[str]] = []
        self.inspected = 0
        self.error = "boom"
        self._lock = threading.Lock()

    def inspect(self, image: str) -> str:
        self.inspected += 1
        return self.images.get(image, "")

    def run(self, args: list[str], timeout: float):
        import subprocess

        with self._lock:
            self.calls.append(args)
        time.sleep(self.delay)
        ok = False
        if args[0] == "pull":
            ok = args[-1] in self.pull_ok
            if ok:
                self.images[args[-1]] = "sha256:pulled"
        elif args[0] == "tag":
            self.images[args[2]] = self.images[args[1]]
            ok = True
        elif args[0] == "build":
            ok = self.build_ok
            if ok:
                self.images[args[3]] = "sha256:built"
        return subprocess.CompletedProcess(args, 0 if ok else 1, stdout="", stderr="" if ok else self.error)


def _mgr(tmp_path, fake, pulls=("ghcr/x:latest", "hub/x:latest"), build=True):
    ctx = tmp_path / "repo"
    ctx.mkdir(exist_ok=True)
    (ctx / "Dockerfile").write_text("FROM scratch\n")
    return ImageManager("sigaa:latest", list(pulls), ctx if build else None, tmp_path / "locks", fake.inspect, fake.run)


def test_image_present_needs_nothing(tmp_path):
    fake = FakeDocker(present=True)
    assert _mgr(tmp_path, fake).wait_ready() == "sha256:old"
    assert fake.calls == [] and fake.inspected == 1


def test_docker_turned_off_is_not_reported_as_a_missing_image(tmp_path):
    fake = FakeDocker()
    fake.error = "error during connect: open //./pipe/dockerDesktopLinuxEngine: file not found"
    with pytest.raises(ImageUnavailableError, match="Docker não está respondendo"):
        _mgr(tmp_path, fake).wait_ready()


def test_image_replaced_under_the_same_tag_refreshes_the_lists(tmp_path, starts):
    fake = FakeDocker(present=True)
    out = Collector()
    p = LazyProxy(FAKE, image="sigaa:latest", cache_dir=tmp_path / "cache", out=out, images=_mgr(tmp_path, fake))
    p.handle(INIT)
    out.wait_for(lambda m: m.get("id") == 1)
    p._stop_backend("teste")
    p.manifest = {**p.manifest, "tools/list": {"tools": [{"name": "old_tool", "inputSchema": {"type": "object"}}]}}
    call = {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "ok"}}}

    p.handle({**call, "id": 50})  # same image: the lists stay as they are
    out.wait_for(lambda m: m.get("id") == 50)
    assert not [m for m in out.msgs if m.get("method") == "notifications/tools/list_changed"]
    p._stop_backend("teste")

    fake.images["sigaa:latest"] = "sha256:new"
    p.handle({**call, "id": 51})
    out.wait_for(lambda m: m.get("id") == 51)
    out.wait_for(lambda m: m.get("method") == "notifications/tools/list_changed")
    p.handle({"jsonrpc": "2.0", "id": 52, "method": "tools/list"})
    assert out.wait_for(lambda m: m.get("id") == 52)["result"]["tools"][0]["name"] == "echo"
    p.shutdown()


def test_image_pulled_from_second_registry_and_retagged(tmp_path):
    fake = FakeDocker(pull_ok=("hub/x:latest",))
    _mgr(tmp_path, fake).wait_ready()
    assert [c[0] for c in fake.calls] == ["pull", "pull", "tag"]
    assert fake.inspect("sigaa:latest") == "sha256:pulled"
    assert list((tmp_path / "locks").glob("*.lock")) == []


def test_image_built_when_pulls_fail(tmp_path):
    fake = FakeDocker(build_ok=True)
    _mgr(tmp_path, fake).wait_ready()
    assert [c[0] for c in fake.calls] == ["pull", "pull", "build"]
    assert fake.inspect("sigaa:latest") == "sha256:built"


def test_image_unrecoverable_has_clear_error(tmp_path):
    fake = FakeDocker()
    with pytest.raises(ImageUnavailableError, match="limpeza do Docker"):
        _mgr(tmp_path, fake, build=False).wait_ready()


def test_concurrent_sessions_download_once(tmp_path):
    fake = FakeDocker(pull_ok=("ghcr/x:latest",), delay=0.5)
    managers = [_mgr(tmp_path, fake) for _ in range(3)]
    errors: list[Exception] = []

    def run(m):
        try:
            m.wait_ready()
        except Exception as exc:  # pragma: no cover - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(m,)) for m in managers]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert errors == []
    assert sum(1 for c in fake.calls if c[0] == "pull") == 1


def test_session_opens_from_last_known_manifest_and_recovers_image(tmp_path, starts):
    # 1) image present: first session caches the manifest (exact + last-known)
    fake = FakeDocker(present=True, pull_ok=("ghcr/x:latest",))
    out = Collector()
    p = LazyProxy(FAKE, image="sigaa:latest", cache_dir=tmp_path / "cache", out=out, images=_mgr(tmp_path, fake))
    p.handle(INIT)
    out.wait_for(lambda m: m.get("id") == 1)
    p.shutdown()
    base = starts()

    # 2) `docker system prune -a` removed the image; tamper the cached tool list to see list_changed
    fake.images.clear()
    last = next((tmp_path / "cache").glob("manifest-last-*.json"))
    data = json.loads(last.read_text())
    data["tools/list"] = {"tools": [{"name": "old_tool", "inputSchema": {"type": "object"}}]}
    last.write_text(json.dumps(data))

    out = Collector()
    p = LazyProxy(FAKE, image="sigaa:latest", cache_dir=tmp_path / "cache", out=out, images=_mgr(tmp_path, fake))
    p.handle(INIT)
    assert out.wait_for(lambda m: m.get("id") == 1)["result"]["serverInfo"]["name"] == "fake-sigaa"
    p.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert out.wait_for(lambda m: m.get("id") == 2)["result"]["tools"][0]["name"] == "old_tool"
    assert starts() == base  # opened instantly, no container

    # background recovery pulls the image right after initialize
    deadline = time.monotonic() + 10
    while not fake.inspect("sigaa:latest") and time.monotonic() < deadline:
        time.sleep(0.05)
    assert fake.inspect("sigaa:latest") == "sha256:pulled"

    p.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "ok"}}})
    assert out.wait_for(lambda m: m.get("id") == 3)["result"]["content"][0]["text"] == "ok"
    out.wait_for(lambda m: m.get("method") == "notifications/tools/list_changed")
    p.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/list"})
    assert out.wait_for(lambda m: m.get("id") == 4)["result"]["tools"][0]["name"] == "echo"
    p.shutdown()


def test_call_reports_unrecoverable_image(tmp_path):
    fake = FakeDocker(present=True)
    out = Collector()
    p = LazyProxy(FAKE, image="sigaa:latest", cache_dir=tmp_path / "cache", out=out, images=_mgr(tmp_path, fake, build=False))
    p.handle(INIT)
    out.wait_for(lambda m: m.get("id") == 1)
    p.shutdown()
    fake.images.clear()

    out = Collector()
    p = LazyProxy(FAKE, image="sigaa:latest", cache_dir=tmp_path / "cache", out=out, images=_mgr(tmp_path, fake, build=False))
    p.handle(INIT)
    out.wait_for(lambda m: m.get("id") == 1)
    p.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "echo", "arguments": {}}})
    err = out.wait_for(lambda m: m.get("id") == 5)
    assert "limpeza do Docker" in err["error"]["message"]
    p.shutdown()


def test_server_discover_before_initialize_does_not_start_container(tmp_path, starts):
    _proxy(tmp_path, Collector()).handle(INIT)  # warm cache
    base = starts()
    out = Collector()
    p = _proxy(tmp_path, out)
    p.handle({"jsonrpc": "2.0", "id": 0, "method": "server/discover", "params": {}})
    assert out.wait_for(lambda m: m.get("id") == 0)["error"]["code"] == -32601
    p.handle(INIT)
    res = out.wait_for(lambda m: m.get("id") == 1)["result"]
    assert res["protocolVersion"] and res["capabilities"] and res["serverInfo"]
    assert p.backend is None and starts() == base
    p.shutdown()


def test_initialize_after_backend_started_with_other_params(tmp_path, starts):
    # Regression: a backend already running made initialize reply `{}` (INVALID_RESULT in Claude Code).
    out = Collector()
    p = _proxy(tmp_path, out)
    p._ensure_backend()  # started with the proxy's default params, before any client initialize
    assert p.backend is not None
    params = dict(INIT["params"], protocolVersion="2025-11-25")
    p.handle(dict(INIT, params=params))
    res = out.wait_for(lambda m: m.get("id") == 1)["result"]
    assert res["protocolVersion"] == "2025-11-25"
    assert res["serverInfo"]["name"] == "fake-sigaa"
    p.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "ok"}}})
    assert out.wait_for(lambda m: m.get("id") == 2)["result"]["content"][0]["text"] == "ok"
    p.shutdown()
