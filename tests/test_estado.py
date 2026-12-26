"""State file of the news: whole swaps, one writer at a time and Belém time (invented data only)."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from sigaa_mcp import estado
from sigaa_mcp.config import settings

_RAIZ = Path(__file__).resolve().parent.parent
_GRAVADOR = """
import sys, time
from pathlib import Path
import dotenv
dotenv.load_dotenv = lambda *args, **kwargs: False
from sigaa_mcp import estado

pasta, nome = Path(sys.argv[1]), sys.argv[2]
estado.settings.storage_state_path = pasta / "storage_state.json"
(pasta / f"pronto-{nome}").touch()
while len(list(pasta.glob("pronto-*"))) < 2:
    time.sleep(0.01)
for n in range(25):
    estado.atualizar_conta("conta", lambda registro: registro.setdefault("itens", []).append(f"{nome}{n}"))
"""


@pytest.fixture(autouse=True)
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_state_path", tmp_path / "storage_state.json")
    return tmp_path


def test_guarda_e_le_por_conta():
    ana, bia = estado.codigo_conta("ana.exemplo", "203000000001"), estado.codigo_conta("bia.exemplo")
    assert estado.ler_conta(ana) == {}
    guardado = estado.atualizar_conta(ana, lambda registro: registro.update(semestre_recente="2030.1"))

    assert guardado == estado.ler_conta(ana) == {"semestre_recente": "2030.1", "novidades": []}
    assert estado.ler_conta(bia) == {}
    assert ana == estado.codigo_conta(" Ana.Exemplo ", "203000000001") != estado.codigo_conta("ana.exemplo")


def test_arquivo_nao_diz_de_quem_e_a_conta(pasta):
    estado.atualizar_conta(estado.codigo_conta("ana.exemplo", "203000000001"), lambda registro: None)
    texto = estado.caminho().read_text(encoding="utf-8")
    assert "ana" not in texto and "2030" not in texto
    assert [p.name for p in pasta.iterdir()] == ["novidades.json"]


def test_novidade_sai_do_estado_depois_de_30_dias(monkeypatch):
    monkeypatch.setattr(estado, "agora", lambda: datetime(2030, 3, 31, 12, 0))
    vistas = ["2030-03-01 11:59", "2030-03-01 12:00", "2030-03-31 12:00"]
    registro = estado.atualizar_conta("c", lambda r: r.update(novidades=[{"visto_em": v} for v in vistas]))
    assert [n["visto_em"] for n in registro["novidades"]] == vistas[1:]


@pytest.mark.parametrize("conteudo", ['{"versao": 1, "contas": {"c"', "[]", '{"versao": 99, "contas": {}}', "\x00\x00"])
def test_estado_ilegivel_vira_copia_e_recomeca(pasta, conteudo):
    estado.caminho().write_text(conteudo, encoding="utf-8")
    assert estado.ler_conta("c") == {}
    assert estado.caminho().exists(), "quem só lê não mexe no arquivo"

    estado.atualizar_conta("c", lambda registro: registro.update(novo=True))
    assert estado.ler_conta("c")["novo"] is True
    [copia] = pasta.glob("novidades.corrompido-*.json")
    assert copia.read_text(encoding="utf-8") == conteudo


def test_falha_no_meio_da_gravacao_mantem_o_estado_antigo(pasta, monkeypatch):
    estado.atualizar_conta("c", lambda registro: registro.update(valor=1))
    with pytest.raises(TypeError):
        estado.atualizar_conta("c", lambda registro: registro.update(valor=object()))
    assert estado.ler_conta("c")["valor"] == 1
    assert [p.name for p in pasta.iterdir()] == ["novidades.json"], "sem trava nem temporário esquecidos"


def test_trava_de_processo_morto_deixa_de_valer(pasta, monkeypatch):
    monkeypatch.setattr(estado, "TRAVA_VALE_S", 0.2)
    (pasta / "novidades.lock").write_text("processo-morto", encoding="utf-8")
    estado.atualizar_conta("c", lambda registro: registro.update(valor=1))
    assert estado.ler_conta("c")["valor"] == 1
    assert not (pasta / "novidades.lock").exists()


def test_trava_em_uso_e_respeitada(pasta, monkeypatch):
    monkeypatch.setattr(estado, "ESPERA_MAXIMA_S", 0.2)
    (pasta / "novidades.lock").write_text("outro-processo", encoding="utf-8")
    with pytest.raises(RuntimeError, match="ocupado"):
        estado.atualizar_conta("c", lambda registro: registro.update(valor=1))
    assert (pasta / "novidades.lock").read_text(encoding="utf-8") == "outro-processo"
    assert not estado.caminho().exists()


def test_dois_processos_ao_mesmo_tempo_nao_perdem_nada(pasta):
    processos = [
        subprocess.Popen(
            [sys.executable, "-c", _GRAVADOR, str(pasta), nome], cwd=_RAIZ, stderr=subprocess.PIPE, text=True
        )
        for nome in "ab"
    ]
    erros = [p.communicate(timeout=60)[1] for p in processos]
    assert [p.returncode for p in processos] == [0, 0], erros

    itens = json.loads(estado.caminho().read_text(encoding="utf-8"))["contas"]["conta"]["itens"]
    assert sorted(itens) == sorted(f"{nome}{n}" for nome in "ab" for n in range(25))


def test_hora_de_belem_nao_depende_do_relogio_do_conteiner(monkeypatch):
    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2030, 7, 1, 2, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(estado, "datetime", Relogio)
    assert estado.agora() == datetime(2030, 6, 30, 23, 30)
    assert estado.BELEM.utcoffset(None) == timedelta(hours=-3)
