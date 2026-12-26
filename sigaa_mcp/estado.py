"""State of `consultar_novidades` on disk: one readable JSON file shared by every container.

Each conversation has its own container over the same Windows folder, where ``fcntl`` locks cannot be
trusted: writers take turns through a lock file created with exclusivity and always swap the whole file.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from loguru import logger

from sigaa_mcp.config import settings

VERSAO = 1
DIAS_GUARDADOS = 30
FORMATO_HORA = "%Y-%m-%d %H:%M"
BELEM = timezone(timedelta(hours=-3))
TRAVA_VALE_S = 10.0
ESPERA_MAXIMA_S = 30.0


def agora() -> datetime:
    """Time in Belém (UTC-3 all year), whatever the clock zone of the container."""
    return datetime.now(BELEM).replace(tzinfo=None)


def caminho() -> Path:
    return settings.storage_state_path.parent / "novidades.json"


def codigo_conta(usuario: str, matricula: str = "") -> str:
    """Short code that keeps accounts apart without writing who they are."""
    return hashlib.sha256(f"{usuario.strip().lower()}|{matricula.strip()}".encode()).hexdigest()[:12]


def ler_conta(conta: str) -> dict:
    """Stored data of the account, {} when there is none. Needs no lock: the file is always swapped whole."""
    try:
        return _ler()["contas"].get(conta, {})
    except ValueError:
        return {}


def atualizar_conta(conta: str, mudar: Callable[[dict], None]) -> dict:
    """Apply ``mudar`` to the account as it is on disk now, which another container may have just saved."""
    with _trava():
        try:
            dados = _ler()
        except ValueError as exc:
            copia = caminho().with_name(f"novidades.corrompido-{agora():%Y%m%d-%H%M%S}.json")
            _insistir(lambda: os.replace(caminho(), copia))
            logger.warning(f"Estado das novidades ilegível ({exc}); cópia em {copia.name}, recomeçando do zero.")
            dados = {"versao": VERSAO, "contas": {}}
        registro = dados["contas"].setdefault(conta, {})
        mudar(registro)
        corte = f"{agora() - timedelta(days=DIAS_GUARDADOS):{FORMATO_HORA}}"
        registro["novidades"] = [n for n in registro.get("novidades", []) if n["visto_em"] >= corte]
        _gravar(dados)
        return registro


def _ler() -> dict:
    """Raise ``ValueError`` (JSON and encoding errors included) when the file is not a state of this version."""
    try:
        dados = json.loads(_insistir(lambda: caminho().read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {"versao": VERSAO, "contas": {}}
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO or not isinstance(dados.get("contas"), dict):
        raise ValueError("formato desconhecido")
    return dados


def _gravar(dados: dict) -> None:
    temporario = caminho().with_name(f"novidades.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(temporario, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=1)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        with suppress(OSError):
            temporario.chmod(0o600)
        _insistir(lambda: os.replace(temporario, caminho()))
    finally:
        temporario.unlink(missing_ok=True)


def _insistir(acao: Callable[[], Any]) -> Any:
    """Windows refuses to read, delete or swap a file that another process has open: try again for 2 s."""
    for _ in range(40):
        try:
            return acao()
        except PermissionError:
            time.sleep(0.05)
    return acao()


@contextmanager
def _trava() -> Iterator[None]:
    """One writer at a time, among containers too.

    A lock that keeps the same owner for ``TRAVA_VALE_S`` was left behind by a dead process. The wait is
    measured here, because the date of a file in the shared folder comes from another clock.
    """
    trava = caminho().with_name("novidades.lock")
    trava.parent.mkdir(parents=True, exist_ok=True)
    eu, dono = uuid.uuid4().hex, None
    inicio = visto = time.monotonic()
    while True:
        try:
            with open(trava, "x", encoding="utf-8") as arquivo:
                arquivo.write(eu)
            break
        except (FileExistsError, PermissionError) as exc:  # Windows denies a name that is being deleted
            atual, instante = _dono(trava), time.monotonic()
            if atual != dono:
                dono, visto = atual, instante
            elif instante - visto > TRAVA_VALE_S:
                with suppress(OSError):
                    trava.unlink()
            if instante - inicio > ESPERA_MAXIMA_S:
                raise RuntimeError(f"O estado das novidades está ocupado há {ESPERA_MAXIMA_S:.0f} s.") from exc
            time.sleep(0.05)
    try:
        yield
    finally:
        if _dono(trava) == eu:
            with suppress(OSError):
                _insistir(trava.unlink)


def _dono(trava: Path) -> str:
    try:
        return trava.read_text(encoding="utf-8")
    except OSError:
        return ""
