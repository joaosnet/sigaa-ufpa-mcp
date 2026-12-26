#!/usr/bin/env python3
"""Lazy stdio proxy for the SIGAA UFPA MCP Docker server (standard library only).

Every Claude Code / Antigravity session spawns its MCP servers at startup and keeps them alive for
the whole session, even when they are never used. Running ``docker run -i --rm sigaa-ufpa-mcp``
directly therefore leaves one ~110 MiB container per open session.

This proxy is what the client launches instead. It:

* answers ``initialize``, ``ping`` and the ``*/list`` discovery requests from a cached manifest
  (keyed by the Docker image ID + client capabilities, with a "last known" copy per image name so a
  session still opens instantly after ``docker system prune -a`` removed the image);
* starts the backend container only when a real request arrives (``tools/call``, ``resources/read``,
  ``prompts/get``...), replaying the client's ``initialize`` handshake to it;
* stops the container after ``--idle`` seconds without traffic and no request in flight;
* recovers a missing image by itself: ``docker pull`` from each ``--pull`` reference (re-tagged as
  ``--image``), falling back to ``docker build`` of ``--build-context``. The recovery starts in the
  background as soon as a session opens and is serialized across processes with a lock file, so
  several clients never download the image at the same time.

Usage::

    python sigaa_mcp_proxy.py --image sigaa-ufpa-mcp:latest --idle 300 \\
        --pull ghcr.io/joaosnet/sigaa-ufpa-mcp:latest --pull joaosnet/sigaa-ufpa-mcp:latest \\
        -- docker run -i --rm ... sigaa-ufpa-mcp:latest /app/server.py

All logging goes to stderr; stdout carries only JSON-RPC.
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Optional

LOCAL_LIST_METHODS = ("tools/list", "prompts/list", "resources/list", "resources/templates/list")
MANIFEST_VERSION = 1
_INTERNAL_PREFIX = "__sigaa_proxy__"
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEFAULT_BUILD_CONTEXT = Path(__file__).resolve().parents[1]
STARTUP_LINES = 6  # last stderr lines kept to explain a container that never started
_DOCKER_OFF = ("error during connect", "failed to connect to the docker api", "cannot connect to the docker daemon")


def log(msg: str) -> None:
    sys.stderr.write(f"[sigaa-proxy] {msg}\n")
    sys.stderr.flush()


def default_cache_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "sigaa-mcp-proxy"


def _short_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()[:24]


def _docker(args: list[str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_CREATE_NO_WINDOW,
    )


def image_id(image: str) -> str:
    """Docker image ID (changes on every rebuild/pull). Empty string when missing or docker is unavailable."""
    if not image:
        return ""
    try:
        out = _docker(["image", "inspect", "-f", "{{.Id}}", image], timeout=20)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


class ImageUnavailableError(RuntimeError):
    """The backend image is missing and could not be pulled or built."""


class ImageManager:
    """Make sure the backend image exists locally; pull or build it when a Docker cleanup removed it."""

    LOCK_STALE_S = 90.0

    def __init__(
        self,
        image: str,
        pull_refs: list[str],
        build_context: Optional[Path],
        lock_dir: Path,
        inspect: Callable[[str], str] = image_id,
        runner: Callable[[list[str], float], subprocess.CompletedProcess] = _docker,
    ) -> None:
        self.image = image
        self.pull_refs = [r for r in pull_refs if r]
        self.build_context = build_context
        self.lock_path = lock_dir / f"image-{_short_hash(image)}.lock"
        self._inspect = inspect
        self._run = runner
        self._thread: Optional[threading.Thread] = None
        self._done = threading.Event()
        self._error: Optional[str] = None
        self._mutex = threading.Lock()
        self.status = ""

    def current_id(self) -> str:
        """ID of the local image; empty when it is missing or no image was configured."""
        return self._inspect(self.image) if self.image else ""

    def present(self) -> bool:
        return not self.image or bool(self.current_id())

    # -- cross-process lock with heartbeat ------------------------------------------------
    def _acquire_lock(self) -> bool:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                atexit.register(self._release_lock)
                return True
            except FileExistsError:
                try:
                    age = time.time() - self.lock_path.stat().st_mtime
                except FileNotFoundError:
                    continue
                if age > self.LOCK_STALE_S:
                    log("removendo trava de recuperação abandonada por outro processo.")
                    self.lock_path.unlink(missing_ok=True)
                    continue
                if self.present():  # another process finished the recovery meanwhile
                    return False
                self.status = "aguardando outra sessão terminar de baixar a imagem"
                time.sleep(2.0)

    def _release_lock(self) -> None:
        try:
            self.lock_path.unlink(missing_ok=True)
        except Exception:
            pass

    def _heartbeat(self, stop: threading.Event) -> None:
        while not stop.wait(10.0):
            try:
                os.utime(self.lock_path, None)
            except Exception:
                pass

    # -- recovery ---------------------------------------------------------------------------
    def _recover(self) -> None:
        if self.present():
            return
        if not self._acquire_lock():
            return
        stop = threading.Event()
        threading.Thread(target=self._heartbeat, args=(stop,), daemon=True).start()
        errors: list[str] = []
        try:
            if self.present():
                return
            for ref in self.pull_refs:
                self.status = f"baixando {ref}"
                log(f"imagem {self.image} ausente; baixando {ref}...")
                started = time.monotonic()
                res = self._run(["pull", "--quiet", ref], 1800)
                if res.returncode == 0:
                    if ref != self.image:
                        tag = self._run(["tag", ref, self.image], 60)
                        if tag.returncode != 0:
                            errors.append(f"docker tag {ref}: {tag.stderr.strip()[:200]}")
                            continue
                    log(f"imagem recuperada de {ref} em {time.monotonic() - started:.0f}s.")
                    return
                errors.append(f"docker pull {ref}: {(res.stderr or res.stdout).strip()[:200]}")
                log(f"falha ao baixar {ref}: {(res.stderr or res.stdout).strip()[:200]}")
            if self.build_context and (self.build_context / "Dockerfile").is_file():
                self.status = f"reconstruindo a imagem a partir de {self.build_context}"
                log(f"reconstruindo {self.image} a partir de {self.build_context} (pode levar alguns minutos)...")
                started = time.monotonic()
                res = self._run(["build", "-q", "-t", self.image, str(self.build_context)], 3600)
                if res.returncode == 0:
                    log(f"imagem reconstruída em {time.monotonic() - started:.0f}s.")
                    return
                errors.append(f"docker build: {(res.stderr or res.stdout).strip()[-300:]}")
            if any(mark in err.lower() for err in errors for mark in _DOCKER_OFF):
                raise ImageUnavailableError("o Docker não está respondendo (o Docker Desktop está aberto?): " + errors[0])
            raise ImageUnavailableError(
                f"Imagem Docker '{self.image}' não encontrada (provavelmente removida por uma limpeza do Docker) "
                "e não foi possível recuperá-la: " + (" | ".join(errors) or "nenhuma origem configurada")
            )
        finally:
            stop.set()
            self._release_lock()
            self.status = ""

    def _run_recovery(self) -> None:
        try:
            self._recover()
        except ImageUnavailableError as exc:
            self._error = str(exc)
        except Exception as exc:
            self._error = f"Falha ao recuperar a imagem Docker '{self.image}': {exc}"
        finally:
            self._done.set()

    def start_background(self) -> None:
        """Kick off recovery if the image is missing (no-op when present or already running)."""
        with self._mutex:
            if self._thread is not None and self._thread.is_alive():
                return
            if self.present():
                return
            self._done.clear()
            self._error = None
            self._thread = threading.Thread(target=self._run_recovery, daemon=True)
            self._thread.start()

    def wait_ready(self, progress: Optional[Callable[[str], None]] = None, timeout: float = 3600.0) -> str:
        """Block until the image exists, recovering it if needed, and return its ID.

        Raises ImageUnavailableError.
        """
        found = self.current_id()
        if found or not self.image:
            return found
        self.start_background()
        deadline = time.monotonic() + timeout
        while not self._done.wait(5.0):
            if progress is not None:
                progress(self.status or "recuperando a imagem Docker do SIGAA MCP")
            if time.monotonic() > deadline:
                raise ImageUnavailableError(f"Tempo esgotado recuperando a imagem Docker '{self.image}'.")
        if self._error:
            err, self._error = self._error, None
            raise ImageUnavailableError(err)
        found = self.current_id()
        if not found:
            raise ImageUnavailableError(f"Imagem Docker '{self.image}' continua ausente após a recuperação.")
        return found


class Backend:
    """One backend process (the Docker container) speaking newline-delimited JSON-RPC on stdio."""

    def __init__(self, cmd: list[str], on_message, on_exit) -> None:
        self.cmd = cmd
        self._on_message = on_message
        self._on_exit = on_exit
        self.proc: Optional[subprocess.Popen] = None
        self.ready = False
        self._startup_lines: deque[str] = deque(maxlen=STARTUP_LINES)
        self._stderr_thread: Optional[threading.Thread] = None
        self._write_lock = threading.Lock()

    def start(self) -> None:
        self.proc = subprocess.Popen(
            self.cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=_CREATE_NO_WINDOW,
        )
        self._stderr_thread = threading.Thread(target=self._stderr_loop, args=(self.proc,), daemon=True)
        self._stderr_thread.start()
        threading.Thread(target=self._read_loop, args=(self.proc,), daemon=True).start()

    def _stderr_loop(self, proc: subprocess.Popen) -> None:
        """Pass the container log on, keeping only the lines written before it became ready.

        Later lines may carry personal data from SIGAA, so they never reach an error message.
        """
        assert proc.stderr is not None
        for raw in proc.stderr:
            line = raw.decode("utf-8", "replace").rstrip()
            if line and not self.ready:
                self._startup_lines.append(line)
            try:
                sys.stderr.write(line + "\n")
                sys.stderr.flush()
            except (OSError, ValueError):
                pass  # client closed the log: keep reading so the container never blocks

    def startup_failure(self) -> str:
        """Why the container never became ready: exit code plus what Docker wrote."""
        code = None
        if self.proc is not None:
            try:
                code = self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        if self._stderr_thread is not None:
            self._stderr_thread.join(timeout=2)
        detail = " | ".join(self._startup_lines)[-600:] or "sem mensagem de erro"
        return f"o container não iniciou (código {code}): {detail}"

    def _read_loop(self, proc: subprocess.Popen) -> None:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                log(f"ignorando saída não-JSON do backend: {line[:120]!r}")
                continue
            self._on_message(msg)
        proc.wait()
        self._on_exit(proc)

    @property
    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def send(self, msg: dict) -> None:
        if not self.alive:
            raise BrokenPipeError("backend não está em execução")
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        with self._write_lock:
            assert self.proc is not None and self.proc.stdin is not None
            self.proc.stdin.write(data)
            self.proc.stdin.flush()

    def stop(self, timeout: float = 15.0) -> None:
        proc = self.proc
        if proc is None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()  # EOF → server exits → `docker run --rm` removes the container
        except Exception:
            pass
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


class LazyProxy:
    def __init__(
        self,
        backend_cmd: list[str],
        image: str = "",
        idle_timeout: float = 300.0,
        cache_dir: Optional[Path] = None,
        out=None,
        start_timeout: float = 120.0,
        images: Optional[ImageManager] = None,
    ) -> None:
        self.backend_cmd = backend_cmd
        self.image = image
        self.idle_timeout = idle_timeout
        self.cache_dir = cache_dir or default_cache_dir()
        self.start_timeout = start_timeout
        self.images = images or ImageManager(image, [], None, self.cache_dir)
        self._out = out or sys.stdout.buffer
        self._out_lock = threading.Lock()
        self._state_lock = threading.RLock()
        self._start_lock = threading.Lock()

        self.backend: Optional[Backend] = None
        self.backend_ready = False
        self.client_init_params: Optional[dict] = None
        self.manifest: Optional[dict] = None
        self._backend_init_params: Optional[dict] = None
        self._backend_init_result: dict = {}
        self._manifest_exact = False
        self._image_id: Optional[str] = None

        self._inflight: dict[str, Optional[Backend]] = {}  # request -> backend that got it (None: still starting)
        self._last_activity = time.monotonic()
        self._internal_waiters: dict[str, tuple[threading.Event, list, Backend]] = {}
        self._internal_seq = 0
        self.backend_starts = 0
        self._stopping = threading.Event()
        threading.Thread(target=self._idle_loop, daemon=True).start()

    # ------------------------------------------------------------------ output
    def _emit(self, msg: dict) -> None:
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        with self._out_lock:
            self._out.write(data)
            self._out.flush()

    def _reply(self, req_id: Any, result: Any) -> None:
        self._emit({"jsonrpc": "2.0", "id": req_id, "result": result})

    def _error(self, req_id: Any, code: int, message: str) -> None:
        self._emit({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})

    # ------------------------------------------------------------------ manifest cache
    def _client_basis(self) -> dict:
        params = self.client_init_params or {}
        return {
            "v": MANIFEST_VERSION,
            "cmd": self.backend_cmd,
            "protocolVersion": params.get("protocolVersion"),
            "capabilities": params.get("capabilities", {}),
        }

    def _current_image_id(self) -> str:
        if self._image_id is None:
            self._image_id = self.images._inspect(self.image) if self.image else ""
        return self._image_id

    def _exact_path(self) -> Optional[Path]:
        img = self._current_image_id() if self.image else ""
        if self.image and not img:
            return None  # image missing: exact freshness cannot be validated
        return self.cache_dir / f"manifest-{_short_hash({**self._client_basis(), 'image': img})}.json"

    def _last_known_path(self) -> Path:
        return self.cache_dir / f"manifest-last-{_short_hash({**self._client_basis(), 'name': self.image})}.json"

    @staticmethod
    def _read_manifest(path: Optional[Path]) -> Optional[dict]:
        if path is None:
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("initialize") and "tools/list" in data:
                return data
        except Exception:
            pass
        return None

    def _load_manifest(self) -> Optional[dict]:
        exact = self._read_manifest(self._exact_path())
        if exact is not None:
            self._manifest_exact = True
            return exact
        self._manifest_exact = False
        if self.image and not self._current_image_id():
            return self._read_manifest(self._last_known_path())
        return None

    def _save_manifest(self, manifest: dict) -> None:
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            data = json.dumps(manifest, ensure_ascii=False)
            for path in (self._exact_path(), self._last_known_path()):
                if path is None:
                    continue
                tmp = path.with_suffix(".tmp")
                tmp.write_text(data, encoding="utf-8")
                tmp.replace(path)
        except Exception as exc:
            log(f"não foi possível salvar o manifesto em cache: {exc}")

    def _collect_manifest(self, backend: Backend, init_result: dict) -> dict:
        manifest: dict = {"initialize": init_result}
        caps = (init_result or {}).get("capabilities", {})
        for method, cap in (
            ("tools/list", "tools"),
            ("prompts/list", "prompts"),
            ("resources/list", "resources"),
            ("resources/templates/list", "resources"),
        ):
            if cap not in caps:
                continue
            resp = self._internal_request(backend, method, {})
            if "result" in resp:
                manifest[method] = resp["result"]
        return manifest

    # ------------------------------------------------------------------ backend lifecycle
    def _on_backend_message(self, msg: dict) -> None:
        msg_id = msg.get("id")
        if isinstance(msg_id, str) and msg_id.startswith(_INTERNAL_PREFIX) and "method" not in msg:
            waiter = self._internal_waiters.pop(msg_id, None)
            if waiter is not None:
                waiter[1].append(msg)
                waiter[0].set()
            return
        if "method" not in msg and msg_id is not None:
            with self._state_lock:
                self._inflight.pop(json.dumps(msg_id), None)
                self._last_activity = time.monotonic()
        self._emit(msg)

    def _on_backend_exit(self, proc: subprocess.Popen) -> None:
        # Wake this backend's handshake waiters first (a starter thread may be blocked on them),
        # but never those of a newer backend that is starting while this one shuts down.
        for waiter in list(self._internal_waiters.values()):
            if waiter[2].proc is proc:
                waiter[0].set()
        with self._state_lock:
            if self.backend is None or self.backend.proc is not proc:
                return
            # Requests still waiting for the start are answered by `_forward`, with the real reason.
            orphaned = [raw_id for raw_id, sent_to in self._inflight.items() if sent_to is self.backend]
            for raw_id in orphaned:
                del self._inflight[raw_id]
            self.backend = None
            self.backend_ready = False
        for raw_id in orphaned:
            self._error(
                json.loads(raw_id),
                -32603,
                f"Servidor SIGAA (container) encerrou durante a requisição (código {proc.returncode}).",
            )
        if not self._stopping.is_set():
            log(f"container encerrado (código {proc.returncode}).")

    def _internal_request(self, backend: Backend, method: str, params: dict) -> dict:
        with self._state_lock:
            self._internal_seq += 1
            req_id = f"{_INTERNAL_PREFIX}{self._internal_seq}"
        event = threading.Event()
        box: list = []
        self._internal_waiters[req_id] = (event, box, backend)
        try:
            backend.send({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})
        except OSError:  # it died before reading the request
            self._internal_waiters.pop(req_id, None)
            raise RuntimeError(backend.startup_failure()) from None
        if not event.wait(self.start_timeout) or not box:
            self._internal_waiters.pop(req_id, None)
            if not backend.alive:
                raise RuntimeError(backend.startup_failure())
            raise TimeoutError(f"backend não respondeu a {method}")
        return box[0]

    def _ensure_backend(self, progress: Optional[Callable[[str], None]] = None) -> dict:
        """Start the backend (if needed) and complete the MCP handshake. Returns its initialize result."""
        with self._start_lock:
            stale: Optional[Backend] = None
            with self._state_lock:
                if self.backend is not None and self.backend.alive and self.backend_ready:
                    if self._backend_init_params == self.client_init_params:
                        return self._backend_init_result
                    stale = self.backend  # handshaken with other params (e.g. before the client's initialize)
                    self.backend = None
                    self.backend_ready = False
            if stale is not None:
                log("reiniciando o container com os parâmetros de initialize do cliente.")
                stale.stop()
            found = self.images.wait_ready(progress)
            if self._image_id not in (None, found):
                self._manifest_exact = False  # recovered or replaced under the same tag: read the lists again
            self._image_id = found

            log("iniciando container do SIGAA MCP sob demanda...")
            started = time.monotonic()
            backend = Backend(self.backend_cmd, self._on_backend_message, self._on_backend_exit)
            with self._state_lock:
                self.backend = backend
                self.backend_ready = False
            backend.start()
            self.backend_starts += 1
            params = self.client_init_params or {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "sigaa-mcp-proxy", "version": "1"},
            }
            try:
                resp = self._internal_request(backend, "initialize", params)
            except Exception:
                backend.stop()
                raise
            if "result" not in resp:
                backend.stop()
                raise RuntimeError(f"falha no initialize do backend: {resp.get('error')}")
            backend.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            backend.ready = True
            with self._state_lock:
                self.backend_ready = True
                self._backend_init_params = self.client_init_params
                self._backend_init_result = resp["result"]
                self._last_activity = time.monotonic()
            log(f"container pronto em {time.monotonic() - started:.1f}s.")
            if self.manifest is not None and not self._manifest_exact:
                self._refresh_manifest(backend, resp["result"])
            return resp["result"]

    def _refresh_manifest(self, backend: Backend, init_result: dict) -> None:
        """Served a stale/last-known manifest: re-read the lists from the running image and notify changes."""
        try:
            fresh = self._collect_manifest(backend, init_result)
        except Exception as exc:
            log(f"não foi possível atualizar o manifesto: {exc}")
            return
        old = self.manifest or {}
        self._save_manifest(fresh)
        self.manifest = fresh
        self._manifest_exact = True
        for method, note in (
            ("tools/list", "notifications/tools/list_changed"),
            ("prompts/list", "notifications/prompts/list_changed"),
            ("resources/list", "notifications/resources/list_changed"),
        ):
            if old.get(method) != fresh.get(method):
                self._emit({"jsonrpc": "2.0", "method": note})

    def _stop_backend(self, reason: str) -> None:
        with self._state_lock:
            backend = self.backend
            if backend is None:
                return
            self.backend = None
            self.backend_ready = False
        log(f"encerrando container ({reason}).")
        backend.stop()

    def _idle_loop(self) -> None:
        while not self._stopping.wait(1.0):
            if self.idle_timeout <= 0:
                continue
            with self._state_lock:
                idle_for = time.monotonic() - self._last_activity
                should_stop = (
                    self.backend is not None and self.backend_ready and not self._inflight and idle_for >= self.idle_timeout
                )
            if should_stop:
                self._stop_backend(f"{self.idle_timeout:.0f}s sem uso")

    # ------------------------------------------------------------------ client messages
    def _initialize(self, msg: dict) -> None:
        msg_id = msg.get("id")
        self.client_init_params = msg.get("params") or {}
        try:
            manifest = self._load_manifest()
            if manifest is None:
                # First run for this image/client: read the real lists from the backend once.
                init_result = self._ensure_backend()
                with self._state_lock:
                    backend = self.backend
                assert backend is not None
                manifest = self._collect_manifest(backend, init_result)
                self._save_manifest(manifest)
                self._manifest_exact = True
            self.manifest = manifest
            self._reply(msg_id, manifest["initialize"])
        except Exception as exc:
            log(f"falha ao inicializar: {exc}")
            self._error(msg_id, -32603, f"Não foi possível iniciar o servidor SIGAA via Docker: {exc}")
            return
        # Image wiped by a Docker cleanup? Start recovering it now, before the first real call.
        threading.Thread(target=self.images.start_background, daemon=True).start()

    def handle(self, msg: dict) -> None:
        method = msg.get("method")
        msg_id = msg.get("id")
        with self._state_lock:
            self._last_activity = time.monotonic()

        if method is None:  # response from the client to a backend-initiated request
            if self.backend is not None and self.backend.alive:
                self.backend.send(msg)
            return

        if method == "initialize":
            self._initialize(msg)
            return

        if msg_id is None:  # notification
            if method == "notifications/initialized":
                return
            if self.backend is not None and self.backend.alive:
                try:
                    self.backend.send(msg)
                except Exception:
                    pass
            return

        if method == "ping":
            self._reply(msg_id, {})
            return

        if self.client_init_params is None:
            # Pre-initialize probes (Claude Code sends `server/discover` first) must not start the
            # container with default params. Answer like the backend would, so the client falls back
            # to a regular `initialize` handshake.
            if method == "server/discover":
                self._error(msg_id, -32601, "Method not found")
            else:
                self._error(msg_id, -32002, "Server not initialized: send 'initialize' first")
            return

        if method in LOCAL_LIST_METHODS and self.manifest and method in self.manifest and not (msg.get("params") or {}).get("cursor"):
            self._reply(msg_id, self.manifest[method])
            return

        with self._state_lock:
            self._inflight[json.dumps(msg_id)] = None
        threading.Thread(target=self._forward, args=(msg,), daemon=True).start()

    def _forward(self, msg: dict) -> None:
        msg_id = msg.get("id")
        token = ((msg.get("params") or {}).get("_meta") or {}).get("progressToken")
        ticks = [0]

        def progress(text: str) -> None:
            if token is None:
                return
            ticks[0] += 1
            self._emit(
                {
                    "jsonrpc": "2.0",
                    "method": "notifications/progress",
                    "params": {"progressToken": token, "progress": ticks[0], "message": text},
                }
            )

        try:
            self._ensure_backend(progress)
            with self._state_lock:
                backend = self.backend
                if backend is not None:
                    self._inflight[json.dumps(msg_id)] = backend
            if backend is None:
                raise RuntimeError("o container encerrou logo após iniciar")
            backend.send(msg)
        except Exception as exc:
            key = json.dumps(msg_id)
            with self._state_lock:
                pending = key in self._inflight  # the exit handler may already have answered it
                self._inflight.pop(key, None)
            log(f"falha ao encaminhar {msg.get('method')}: {exc}")
            if pending:
                self._error(msg_id, -32603, f"Servidor SIGAA indisponível (Docker): {exc}")

    def serve(self, stdin=None) -> None:
        stream = stdin or sys.stdin.buffer
        try:
            for raw in stream:
                line = raw.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    self._emit({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                    continue
                if isinstance(msg, list):
                    for item in msg:
                        self.handle(item)
                else:
                    self.handle(msg)
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        self._stopping.set()
        self._stop_backend("cliente desconectou")


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        print("uso: sigaa_mcp_proxy.py [--image IMG] [--pull REF]... [--idle SEG] -- <comando do backend...>", file=sys.stderr)
        return 2
    split = argv.index("--")
    parser = argparse.ArgumentParser(description="Proxy stdio sob demanda para o SIGAA UFPA MCP em Docker.")
    parser.add_argument("--image", default="", help="Imagem local usada pelo comando (o ID dela invalida o cache).")
    parser.add_argument(
        "--pull",
        action="append",
        default=[],
        help="Referência remota para baixar quando a imagem sumir (pode repetir; tentadas em ordem).",
    )
    parser.add_argument(
        "--build-context",
        default=str(DEFAULT_BUILD_CONTEXT),
        help="Pasta com Dockerfile para reconstruir a imagem se o pull falhar ('' desativa).",
    )
    parser.add_argument(
        "--idle",
        type=float,
        default=float(os.environ.get("SIGAA_PROXY_IDLE_S", "300")),
        help="Segundos sem uso até encerrar o container (0 = nunca).",
    )
    parser.add_argument("--cache-dir", default="", help="Diretório do manifesto em cache.")
    opts = parser.parse_args(argv[:split])
    backend_cmd = argv[split + 1 :]
    if not backend_cmd:
        print("comando do backend vazio após '--'", file=sys.stderr)
        return 2
    cache_dir = Path(opts.cache_dir) if opts.cache_dir else default_cache_dir()
    images = ImageManager(
        opts.image,
        opts.pull,
        Path(opts.build_context) if opts.build_context else None,
        cache_dir,
    )
    proxy = LazyProxy(backend_cmd, image=opts.image, idle_timeout=opts.idle, cache_dir=cache_dir, images=images)
    proxy.serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
