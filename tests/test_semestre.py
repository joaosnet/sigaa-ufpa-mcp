"""One semester rule for every reading."""

from __future__ import annotations

import pytest

from sigaa_mcp.semestre import escolher_semestre, normalizar_semestre


@pytest.mark.parametrize(
    ("digitado", "esperado"),
    [
        ("2026.4", "2026.4"),
        ("2026/4", "2026.4"),
        ("2026-4", "2026.4"),
        (" 2026 4 ", "2026.4"),
        ("20264", "2026.4"),
        ("TODOS", "todos"),
        ("todas", "todos"),
        ("*", "todos"),
        ("", ""),
        (None, ""),
        ("semestre passado", "semestre passado"),
    ],
)
def test_normalizar_semestre(digitado, esperado):
    assert normalizar_semestre(digitado) == esperado


def test_sem_pedido_usa_o_mais_recente_e_ignora_linha_sem_semestre():
    escolha = escolher_semestre(None, ["2024.4", "--", "", "2026.4", "2026.2", "2026.4"])
    assert escolha.usado == "2026.4"
    assert escolha.disponiveis == ("2026.4", "2026.2", "2024.4")
    assert escolha.aceita("2026.4") and not escolha.aceita("2026.2")
    assert escolha.resumo() == {"semestre": "2026.4"}


def test_todos_aceita_qualquer_semestre():
    escolha = escolher_semestre("todos", ["2024.4", "2026.4"])
    assert escolha.todos and not escolha.inexistente
    assert escolha.aceita("2024.4") and escolha.aceita("")
    assert escolha.resumo() == {"semestre": "todos"}


def test_semestre_que_nao_existe_mostra_os_que_existem():
    escolha = escolher_semestre("2019/2", ["2024.4", "2026.4"])
    assert escolha.inexistente
    assert not escolha.aceita("2026.4")
    assert escolha.resumo() == {"semestre": "2019.2", "semestres_disponiveis": ["2026.4", "2024.4"]}


def test_sem_nenhum_semestre_nao_descarta_nada():
    escolha = escolher_semestre("", [])
    assert escolha.aceita("") and not escolha.inexistente
    assert escolha.resumo() == {"semestre": "não informado"}
