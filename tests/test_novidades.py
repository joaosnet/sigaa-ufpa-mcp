"""`consultar_novidades`: only what changed, and a failed reading is never "nothing new" (invented data only)."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta

import pytest
from fastmcp import Client

from sigaa_mcp import estado
from sigaa_mcp.config import settings
from sigaa_mcp.flows import novidades as nv
from sigaa_mcp.schemas import (
    ArquivoTurma,
    AtividadePendente,
    AvisoTurma,
    ConteudoTurmaVirtual,
    FrequenciaTurma,
    NotaDisciplina,
    SecaoNaoLida,
    TurmaHistorica,
)
from sigaa_mcp.session import AuthenticationRequiredError, SigaaSessionManager
from sigaa_mcp.ui_components import serialize_summary_json
from tests.diploma_falso import com_diploma
from tests.sigaa_falso import Turma, chamar, sigaa as sigaa_simulado  # noqa: F401


def nota(codigo="AB00001", disciplina="Exemplo", semestre="2030.1", situacao="MATRICULADO", **campos):
    return NotaDisciplina(semestre=semestre, codigo=codigo, disciplina=disciplina, situacao=situacao, **campos)


def turma(codigo="AB00001", disciplina="Exemplo", semestre="2030.1"):
    return TurmaHistorica(semestre=semestre, codigo=codigo, disciplina=disciplina, turma="01", front_end_id=codigo)


def frequencia(presencas=10, aulas=10):
    faltas = aulas - presencas
    return FrequenciaTurma(
        presencas=presencas, aulas_ministradas=aulas, faltas=faltas, aulas_carga_horaria=60, faltas_restantes=15 - faltas
    )


def aviso(titulo="Aula de revisão", data="20/03/2030"):
    return AvisoTurma(disciplina="Exemplo", titulo=titulo, data=data)


def arquivo(titulo="Lista 5", id_arquivo="501", topico="Semana 3"):
    return ArquivoTurma(titulo=titulo, topico=topico, id_arquivo=id_arquivo)


def atividade(titulo="Trabalho 1", prazo="01/03/2030 a 30/03/2030", concluida=False):
    situacao = "Concluída/Enviada" if concluida else "Aberta/Pendente"
    return AtividadePendente(disciplina="Exemplo", titulo=titulo, prazo=prazo, situacao=situacao, concluida=concluida)


def pedido(data="02/03/2030 às 09:15", status="AGUARDANDO ANÁLISE"):
    return {"data": data, "status": status}


class LeiturasFalsas:
    """What each reading of SIGAA gives now: the tests change it between two calls of the tool."""

    def __init__(self) -> None:
        self.hora = datetime(2030, 3, 20, 12, 0)
        self.mgr = SigaaSessionManager()
        self.mgr._username = "usuario.exemplo"
        self.notas, self.turmas, self.freq = [nota()], [turma()], frequencia()
        self.secoes: dict[str, list] = {}  # of the first turma; the others are empty
        self.sem_confirmar: set[str] = set()
        self.fora_do_menu: set[str] = set()
        self.aptos = {"publicada": False, "aviso": "A lista ainda não foi divulgada."}
        self.pedidos = [pedido()]
        self.falhas: dict[str, Exception] = {}
        self.demora: dict[str, float] = {}
        self.menus_na_pagina = 1
        self.paginas: list[str] = []

    async def ler(self, horas: float = 1, **opcoes) -> dict:
        """Next reading, as the client receives it."""
        self.hora += timedelta(hours=horas)
        self.paginas.clear()
        payload = await nv.consultar_novidades_flow(session=self.mgr, **{"idade_maxima_min": 0, **opcoes})
        return json.loads(serialize_summary_json(payload))

    async def abrir(self, pagina: str) -> None:
        self.paginas.append(pagina)
        await asyncio.sleep(self.demora.get(pagina, 0))
        if pagina in self.falhas:
            raise self.falhas[pagina]

    async def portal(self, ctx=None, session=None, fresh=False):
        assert fresh, "as notas saem de um portal recém-aberto"
        await self.abrir("portal")
        return self

    def locator(self, seletor):
        assert seletor == "#formMenu"
        return self

    async def count(self):
        return self.menus_na_pagina

    async def boletim(self, page, ctx=None, session=None):
        await self.abrir("notas")
        return self.notas

    async def todas_as_turmas(self, page, session=None):
        await self.abrir("turmas")
        return self.turmas

    async def turma_virtual(self, page, turma, secoes, limite_noticias, ler_texto_noticias):
        lido = ConteudoTurmaVirtual(disciplina=turma.disciplina)
        for secao in ("todas", *secoes):
            try:
                await self.abrir(f"{turma.disciplina}/{secao}")
            except Exception as exc:
                lido.nao_lido.append(SecaoNaoLida(turma=turma.disciplina, secao=secao, motivo=str(exc)))
                if secao == "todas":
                    return lido
                continue
            if secao == "todas" or secao in self.fora_do_menu:
                continue
            itens = self.secoes.get(secao, []) if turma.codigo == "AB00001" else []
            setattr(lido, secao, itens)
            lido.secoes_lidas.append(secao)
            if not itens and secao not in self.sem_confirmar:
                lido.secoes_vazias.append(secao)
        return lido

    async def mapa_de_frequencia(self, page):
        await self.abrir("frequencia")
        return self.freq

    async def reabrir_turma(self, page, front_end_id):
        return True

    async def texto_do_aviso(self, page, turma, aviso):
        await self.abrir(f"texto: {aviso['titulo']}")
        return {"data": f"{aviso['data'][:10]} 10:01", "texto": f"Texto de {aviso['titulo']}."}

    async def lista_de_aptos(self, ctx=None, session=None):
        await self.abrir("aptos")
        return self.aptos

    async def pedidos_de_diploma(self, ctx=None, session=None):
        await self.abrir("diploma")
        return self.pedidos


@pytest.fixture
def sigaa(tmp_path, monkeypatch):
    falso = LeiturasFalsas()
    monkeypatch.setattr(settings, "storage_state_path", tmp_path / "storage_state.json")
    monkeypatch.setattr(estado, "agora", lambda: falso.hora)
    monkeypatch.setattr(nv, "ensure_authenticated_portal", falso.portal)
    monkeypatch.setattr(nv, "ler_boletim_unlocked", falso.boletim)
    monkeypatch.setattr(nv, "carregar_todas_turmas_unlocked", falso.todas_as_turmas)
    monkeypatch.setattr(nv, "ler_turma_unlocked", falso.turma_virtual)
    for modulo in ("frequencia", "novidades"):
        monkeypatch.setattr(f"sigaa_mcp.flows.{modulo}.ler_frequencia_da_turma_aberta", falso.mapa_de_frequencia)
    monkeypatch.setattr("sigaa_mcp.flows.frequencia._abrir_turma_virtual", falso.reabrir_turma)
    monkeypatch.setattr(nv, "_abrir_aviso", falso.texto_do_aviso)
    monkeypatch.setattr(nv, "ler_aptos_unlocked", falso.lista_de_aptos)
    monkeypatch.setattr(nv, "ler_pedidos_unlocked", falso.pedidos_de_diploma)
    return falso


def _titulos(resposta: dict) -> list[str]:
    return [n["titulo"] for n in resposta.get("novidades", [])]


async def test_nada_novo_e_uma_resposta_curta(sigaa):
    sigaa.secoes = {"arquivos": [arquivo()], "noticias": [aviso(data="01/02/2030")]}
    await sigaa.ler()
    resposta = await sigaa.ler()
    assert resposta == {
        "lido_em": "2030-03-20 14:00",
        "desde": "2030-03-13 14:00",
        "semestre": "2030.1",
        "total_novidades": 0,
    }
    assert sigaa.paginas.count("Exemplo/todas") == 1, "cada turma é aberta uma vez"
    assert not [p for p in sigaa.paginas if p.startswith("texto")]


def _muda(**campos):
    return lambda sigaa: [setattr(sigaa, campo, valor) for campo, valor in campos.items()]


@pytest.mark.parametrize(
    "mudar, esperado",
    [
        (_muda(notas=[nota(unidade_2="8,0")]), {"tipo": "nota", "campo": "unidade_2", "agora": "8,0"}),
        (_muda(notas=[nota(recuperacao="7,5")]), {"tipo": "nota", "campo": "recuperacao", "agora": "7,5"}),
        (_muda(notas=[nota(resultado="BOM")]), {"tipo": "conceito", "agora": "BOM"}),
        (
            _muda(notas=[nota(situacao="APROVADO")]),
            {"tipo": "situacao", "antes": "MATRICULADO", "agora": "APROVADO"},
        ),
        (
            _muda(notas=[nota(faltas="2")]),
            {"tipo": "faltas", "fonte": "boletim", "antes": "0", "agora": "2"},
        ),
        (_muda(freq=frequencia(10, 12)), {"tipo": "faltas", "antes": 0, "agora": 2, "restantes": 13}),
        (
            _muda(freq=frequencia(12, 12)),
            {"tipo": "frequencia", "antes": "10 presenças em 10 aulas", "agora": "12 presenças em 12 aulas"},
        ),
        (
            _muda(secoes={"noticias": [aviso()]}),
            {
                "tipo": "aviso",
                "titulo": "Aula de revisão",
                "data": "20/03/2030 10:01",
                "texto": "Texto de Aula de revisão.",
            },
        ),
        (_muda(secoes={"arquivos": [arquivo()]}), {"tipo": "arquivo", "titulo": "Lista 5", "topico": "Semana 3"}),
        (
            _muda(notas=[nota(), nota("AB00002", "Outra")], turmas=[turma(), turma("AB00002", "Outra")]),
            {"tipo": "turma", "turma": "Outra"},
        ),
    ],
    ids="nota recuperacao conceito situacao faltas-boletim faltas frequencia aviso arquivo turma".split(),
)
async def test_cada_mudanca_aparece_uma_vez(sigaa, mudar, esperado):
    await sigaa.ler()
    mudar(sigaa)
    resposta = await sigaa.ler()
    assert resposta["novidades"] == [{"turma": "Exemplo", "visto_em": "2030-03-20 14:00", **esperado}]
    assert resposta["total_novidades"] == 1 and "nao_lido" not in resposta

    depois = await sigaa.ler(desde=resposta["lido_em"])
    assert depois["total_novidades"] == 0, "a hora da resposta anterior serve de 'desde'"


@pytest.mark.parametrize(
    "secao, tipo", [("tarefas", "tarefa"), ("questionarios", "questionario"), ("avaliacoes", "avaliacao")]
)
async def test_atividade_nova_prazo_mudado_e_entrega(sigaa, secao, tipo):
    base = {"turma": "Exemplo", "tipo": tipo, "titulo": "Trabalho 1"}
    await sigaa.ler()

    sigaa.secoes = {secao: [atividade()]}
    resposta = await sigaa.ler()
    novo = {**base, "visto_em": "2030-03-20 14:00", "prazo": "01/03/2030 a 30/03/2030", "situacao": "Aberta/Pendente"}
    assert resposta["novidades"] == [novo]
    assert resposta["pendencias"] == [{**base, "prazo": "01/03/2030 a 30/03/2030"}]

    sigaa.secoes = {secao: [atividade(prazo="01/03/2030 a 02/04/2030", concluida=True)]}
    resposta = await sigaa.ler()
    base["visto_em"] = "2030-03-20 15:00"
    prazo = {"campo": "prazo", "antes": "01/03/2030 a 30/03/2030", "agora": "01/03/2030 a 02/04/2030"}
    entrega = {"campo": "situacao", "antes": "Aberta/Pendente", "agora": "Concluída/Enviada"}
    assert resposta["novidades"] == [{**base, **prazo}, {**base, **entrega}, novo]
    assert "pendencias" not in resposta


async def test_pendencias_por_prazo_sem_as_vencidas(sigaa):
    sigaa.secoes = {
        "tarefas": [atividade("Sem data", "a combinar"), atividade("Vencida", "19/03/2030")],
        "avaliacoes": [atividade("Prova", "28/03/2030"), atividade("Hoje", "20/03/2030")],
    }
    resposta = await sigaa.ler()
    assert [p["titulo"] for p in resposta["pendencias"]] == ["Hoje", "Prova", "Sem data"]


async def test_primeira_leitura_conta_tudo_e_so_lista_aviso_da_janela(sigaa):
    sigaa.notas = [nota(unidade_1="9,0")]
    sigaa.secoes = {
        "noticias": [aviso("Novo", "18/03/2030"), aviso("Antigo", "05/03/2030"), aviso("Velho", "01/02/2030")],
        "arquivos": [arquivo(), arquivo("Lista 4", "400")],
        "tarefas": [atividade()],
    }
    resposta = await sigaa.ler()
    assert resposta["primeira_leitura"] is True
    assert resposta["contagens"] == {
        "disciplinas": 1,
        "noticias": 3,
        "arquivos": 2,
        "tarefas": 1,
        "questionarios": 0,
        "avaliacoes": 0,
    }
    assert [(n["tipo"], n["titulo"]) for n in resposta["novidades"]] == [("aviso", "Novo")]

    resposta = await sigaa.ler(desde="2030-02-25")
    assert "primeira_leitura" not in resposta
    assert _titulos(resposta) == ["Novo", "Antigo"]
    assert sigaa.paginas.count("texto: Antigo") == 1 and "texto: Novo" not in sigaa.paginas


async def test_primeira_leitura_incompleta_continua_sendo_a_primeira(sigaa):
    sigaa.falhas = {"Exemplo/arquivos": TimeoutError("tempo esgotado")}
    resposta = await sigaa.ler()
    assert resposta["primeira_leitura"] is True and "lido_em" not in resposta

    sigaa.falhas = {}
    sigaa.secoes = {"arquivos": [arquivo()]}
    resposta = await sigaa.ler()
    assert resposta["primeira_leitura"] is True and resposta["contagens"]["arquivos"] == 1
    assert "novidades" not in resposta, "arquivo não tem data: na primeira vez que a seção é lida, nada é novidade"


async def test_janela_padrao_de_7_dias_e_desde(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"arquivos": [arquivo()]}
    assert _titulos(await sigaa.ler()) == ["Lista 5"]
    assert _titulos(await sigaa.ler(horas=7 * 24 - 1)) == ["Lista 5"]
    assert _titulos(await sigaa.ler()) == []
    assert _titulos(await sigaa.ler(desde="2030-03-20 13:59")) == ["Lista 5"]
    assert _titulos(await sigaa.ler(desde="2030-03-20 14:00")) == []


@pytest.mark.parametrize(
    "texto, esperado",
    [
        (None, "2030-03-13 12:00"),
        ("  ", "2030-03-13 12:00"),
        ("2030-03-19 08:05", "2030-03-19 08:05"),
        ("2030-03-19T08:05", "2030-03-19 08:05"),
        ("2030-03-19", "2030-03-19 00:00"),
        ("19/03/2030", "2030-03-19 00:00"),
        ("01/01/2030", "2030-02-18 12:00"),
    ],
)
def test_desde_aceita_data_com_e_sem_hora(sigaa, texto, esperado):
    assert f"{nv.interpretar_desde(texto):%Y-%m-%d %H:%M}" == esperado


@pytest.mark.parametrize("texto, erro", [("ontem", "Não entendi 'desde'"), ("21/03/2030", "está no futuro")])
async def test_desde_invalido_da_erro_claro_sem_abrir_o_sigaa(sigaa, texto, erro):
    with pytest.raises(ValueError, match=erro):
        await sigaa.ler(horas=0, desde=texto)
    assert sigaa.paginas == []


async def test_secao_que_falha_guarda_o_estado_antigo(sigaa):
    sigaa.secoes = {"arquivos": [arquivo("Lista 4", "400")]}
    completa = await sigaa.ler()

    sigaa.secoes["arquivos"].append(arquivo())
    sigaa.falhas = {
        "Exemplo/arquivos": TimeoutError("Timeout 20000ms exceeded.\nCall log:\n  - waiting for navigation"),
        "frequencia": TimeoutError("tempo esgotado"),
        "notas": RuntimeError("tempo esgotado"),
    }
    resposta = await sigaa.ler()
    assert resposta["nao_lido"] == [
        {"secao": "notas", "motivo": "tempo esgotado"},
        {"turma": "Exemplo", "secao": "arquivos", "motivo": "Timeout 20000ms exceeded."},
        {"turma": "Exemplo", "secao": "frequencia", "motivo": "tempo esgotado"},
    ]
    assert resposta["lido_em"] == completa["lido_em"], "leitura incompleta não conta como lida"

    sigaa.falhas = {}
    resposta = await sigaa.ler()
    assert _titulos(resposta) == ["Lista 5"] and "nao_lido" not in resposta


async def test_secao_vazia_so_vale_com_a_confirmacao_do_sigaa(sigaa):
    itens = {"arquivos": [arquivo()], "tarefas": [atividade()]}
    sigaa.secoes = itens
    await sigaa.ler()

    sigaa.secoes, sigaa.sem_confirmar = {}, {"arquivos", "tarefas"}
    resposta = await sigaa.ler()
    assert {(n["secao"], n["motivo"]) for n in resposta["nao_lido"]} == {
        ("arquivos", "veio sem itens e sem dizer que está vazia"),
        ("tarefas", "veio sem itens e sem dizer que está vazia"),
    }
    assert len(resposta["pendencias"]) == 1, "o que já se sabia continua valendo"

    sigaa.sem_confirmar = set()
    resposta = await sigaa.ler()
    assert resposta["total_novidades"] == 0 and not {"nao_lido", "pendencias"} & set(resposta)

    sigaa.secoes = itens
    resposta = await sigaa.ler()
    assert resposta["total_novidades"] == 0, "item que some e volta não é novidade"
    assert len(resposta["pendencias"]) == 1


async def test_secao_fora_do_menu(sigaa):
    sigaa.fora_do_menu = {"questionarios"}
    assert "nao_lido" not in await sigaa.ler(), "a turma pode não ter a seção"
    sigaa.fora_do_menu = set()
    sigaa.secoes = {"questionarios": [atividade()]}
    assert _titulos(await sigaa.ler()) == ["Trabalho 1"]
    sigaa.fora_do_menu = {"questionarios"}
    [falha] = (await sigaa.ler())["nao_lido"]
    assert (falha["secao"], falha["motivo"]) == ("questionarios", "sumiu do menu da turma")


async def test_turma_que_nao_abre_nao_derruba_as_outras(sigaa):
    sigaa.turmas = [turma("AB00002", "Outra"), turma()]
    await sigaa.ler()
    sigaa.secoes = {"arquivos": [arquivo()]}
    sigaa.falhas = {"Outra/todas": RuntimeError("não abriu")}
    resposta = await sigaa.ler()
    assert resposta["nao_lido"] == [{"turma": "Outra", "secao": "todas", "motivo": "não abriu"}]
    assert _titulos(resposta) == ["Lista 5"]

    sigaa.falhas, sigaa.fora_do_menu = {}, set(nv.SECOES)
    resposta = await sigaa.ler()
    assert [n["motivo"] for n in resposta["nao_lido"]] == ["a turma abriu sem nenhuma destas seções no menu"] * 2


async def test_frequencia_fora_do_menu_so_vale_com_o_menu_na_pagina(sigaa):
    sigaa.freq = None
    assert "nao_lido" not in await sigaa.ler(), "a turma pode não publicar a frequência"
    sigaa.menus_na_pagina = 0
    [falha] = (await sigaa.ler())["nao_lido"]
    assert (falha["secao"], falha["motivo"]) == ("frequencia", "A página da turma virtual veio sem o menu.")


async def test_paginas_que_voltam_sem_o_que_ja_tinham(sigaa):
    await sigaa.ler()
    sigaa.notas, sigaa.freq = [nota(semestre="2029.4")], FrequenciaTurma()
    resposta = await sigaa.ler()
    assert [(n["secao"], n["motivo"]) for n in resposta["nao_lido"]] == [
        ("notas", "o boletim veio sem as linhas deste semestre"),
        ("frequencia", "veio sem os números que já tinha"),
    ]
    sigaa.notas, sigaa.freq = [nota()], frequencia()
    sigaa.turmas = [turma(semestre="2029.4")]
    [falha] = (await sigaa.ler())["nao_lido"]
    assert falha == {"secao": "turmas", "motivo": "a lista veio sem as turmas deste semestre"}
    sigaa.turmas = []
    assert (await sigaa.ler())["nao_lido"] == [{"secao": "turmas", "motivo": "a página veio sem nenhuma linha"}]
    sigaa.turmas = [turma()]
    assert (await sigaa.ler())["total_novidades"] == 0


async def test_aviso_com_e_sem_hora_e_o_mesmo(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"noticias": [aviso(data="20/03/2030")]}
    await sigaa.ler()
    sigaa.secoes = {"noticias": [aviso("AULA DE REVISÃO ", "20/03/2030 10:01")]}
    resposta = await sigaa.ler()
    assert _titulos(resposta) == ["Aula de revisão"]


async def test_itens_com_o_mesmo_titulo_nao_se_confundem(sigaa):
    sigaa.secoes = {"noticias": [aviso()], "arquivos": [arquivo(), arquivo("Sem id", "")], "tarefas": [atividade()]}
    await sigaa.ler()
    sigaa.secoes = {
        "noticias": [aviso(), aviso()],
        "arquivos": [arquivo(id_arquivo="502", topico="Semana 4"), arquivo(), *[arquivo("Sem id", "")] * 2],
        "tarefas": [atividade(), atividade(prazo="09/04/2030")],
    }
    resposta = await sigaa.ler(desde="2030-03-20 13:00")
    assert [(n["tipo"], n["titulo"], n.get("topico")) for n in resposta["novidades"]] == [
        ("aviso", "Aula de revisão", None),
        ("arquivo", "Lista 5", "Semana 4"),
        ("arquivo", "Sem id", "Semana 3"),
        ("tarefa", "Trabalho 1", None),
    ]
    assert (await sigaa.ler(desde="2030-03-20 14:00"))["total_novidades"] == 0


async def test_aviso_postado_duas_vezes_aparece_uma_vez(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"noticias": [aviso(), aviso(), aviso("Outro aviso")]}
    resposta = await sigaa.ler()
    assert _titulos(resposta) == ["Aula de revisão", "Outro aviso"] and resposta["total_novidades"] == 2


async def test_mesmo_titulo_com_outro_texto_sao_dois_avisos(sigaa, monkeypatch):
    textos = iter(["Sala 1.", "Sala 2."])

    async def abrir(page, turma, aviso):
        return {"data": "20/03/2030 10:01", "texto": next(textos)}

    await sigaa.ler()
    monkeypatch.setattr(nv, "_abrir_aviso", abrir)
    sigaa.secoes = {"noticias": [aviso(), aviso()]}
    resposta = await sigaa.ler()
    assert sorted(n["texto"] for n in resposta["novidades"]) == ["Sala 1.", "Sala 2."]


def test_aviso_repetido_no_mesmo_dia_nao_toma_a_chave_do_antigo():
    antigo, novo = aviso(data="20/03/2030"), aviso(data="20/03/2030 18:00")
    [chave] = nv._itens("noticias", [antigo])
    assert list(nv._itens("noticias", [novo, antigo])) == [f"{chave}#2", chave], "o SIGAA põe o mais novo em cima"


@pytest.mark.parametrize("vazio", ["", "-", "--"])
async def test_vazio_e_sempre_o_mesmo_vazio(sigaa, vazio):
    sigaa.notas = [nota(unidade_1="--", resultado="")]
    sigaa.secoes = {"tarefas": [atividade(prazo="--")]}
    await sigaa.ler()
    sigaa.notas = [nota(unidade_1=vazio, unidade_2=vazio, resultado=vazio)]
    sigaa.secoes = {"tarefas": [atividade(prazo=vazio)]}
    assert (await sigaa.ler())["total_novidades"] == 0


async def test_faltas_nao_se_repetem_no_boletim(sigaa):
    await sigaa.ler()
    sigaa.freq = frequencia(10, 12)
    await sigaa.ler()
    sigaa.notas = [nota(faltas="2")]
    resposta = await sigaa.ler()
    assert [(n["agora"], n.get("fonte")) for n in resposta["novidades"]] == [(2, None)]
    sigaa.notas = [nota(faltas="4")]
    resposta = await sigaa.ler()
    assert [(n["agora"], n.get("fonte")) for n in resposta["novidades"]] == [("4", "boletim"), (2, None)]


async def test_texto_que_falha_nao_perde_os_outros_e_e_lido_depois(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"noticias": [aviso("Um"), aviso("Dois"), aviso("Três")]}
    sigaa.falhas = {"texto: Dois": TimeoutError("tempo esgotado")}
    resposta = await sigaa.ler()
    assert [(n["titulo"], n.get("texto"), n.get("texto_nao_lido")) for n in resposta["novidades"]] == [
        ("Um", "Texto de Um.", None),
        ("Dois", None, True),
        ("Três", "Texto de Três.", None),
    ]
    falha = {"turma": "Exemplo", "secao": "noticias", "motivo": "Texto de 'Dois': tempo esgotado"}
    assert resposta["nao_lido"] == [falha]
    assert resposta["lido_em"] == "2030-03-20 14:00", "um aviso que nunca abre não pode travar a leitura completa"

    rotina = await sigaa.ler(desde=resposta["lido_em"])
    assert rotina["total_novidades"] == 0 and rotina["nao_lido"] == [falha]

    sigaa.falhas = {}
    rotina = await sigaa.ler(desde=rotina["lido_em"])
    assert [p for p in sigaa.paginas if p.startswith("texto")] == ["texto: Dois"]
    [dois] = rotina["novidades"]
    assert (dois["titulo"], dois["texto"], dois["visto_em"]) == ("Dois", "Texto de Dois.", "2030-03-20 14:00")
    assert (await sigaa.ler(desde=rotina["lido_em"]))["total_novidades"] == 0


async def test_texto_que_falha_na_primeira_leitura_tambem_volta(sigaa):
    sigaa.secoes = {"noticias": [aviso("Um", "18/03/2030"), aviso("Dois", "18/03/2030")]}
    sigaa.falhas = {"texto: Dois": TimeoutError("tempo esgotado")}
    lida = await sigaa.ler()
    sigaa.falhas = {}
    assert _titulos(await sigaa.ler(desde=lida["lido_em"])) == ["Dois"], "o de texto já lido não se repete"


async def test_aviso_apagado_do_sigaa_deixa_de_ser_tentado(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"noticias": [aviso("Um")]}
    sigaa.falhas = {"texto: Um": TimeoutError("tempo esgotado")}
    await sigaa.ler()
    sigaa.secoes = {}
    resposta = await sigaa.ler()
    assert "texto: Um" not in sigaa.paginas and "nao_lido" not in resposta
    assert resposta["novidades"][0]["texto_nao_lido"] is True


async def test_estado_recente_responde_sem_abrir_pagina(sigaa):
    lida = await sigaa.ler()
    sigaa.secoes = {"arquivos": [arquivo()]}

    resposta = await sigaa.ler(horas=0.5, idade_maxima_min=60)
    assert sigaa.paginas == []
    assert resposta["lido_em"] == lida["lido_em"] and resposta["total_novidades"] == 0

    resposta = await sigaa.ler(horas=0.6, idade_maxima_min=60)
    assert sigaa.paginas and _titulos(resposta) == ["Lista 5"]
    await sigaa.ler(horas=0, idade_maxima_min=0)
    assert sigaa.paginas, "zero força a leitura"


async def test_leitura_incompleta_nao_conta_como_recente(sigaa):
    sigaa.falhas = {"Exemplo/arquivos": TimeoutError("tempo esgotado")}
    await sigaa.ler()
    sigaa.falhas = {}
    await sigaa.ler(horas=0, idade_maxima_min=60)
    assert sigaa.paginas


async def test_estado_corrompido_recomeca_como_primeira_leitura(sigaa, tmp_path):
    await sigaa.ler()
    estado.caminho().write_text('{"versao": 1, "contas"', encoding="utf-8")
    resposta = await sigaa.ler()
    assert resposta["primeira_leitura"] is True and resposta["total_novidades"] == 0
    assert len(list(tmp_path.glob("novidades.corrompido-*.json"))) == 1


@pytest.mark.parametrize("onde", [["portal"], ["notas", "turmas"]])
async def test_sigaa_fora_do_ar_responde_do_ultimo_estado(sigaa, onde):
    queda = RuntimeError("Page.goto: net::ERR_CONNECTION_TIMED_OUT\nCall log:\n  - navigating")
    sigaa.falhas = dict.fromkeys(onde, queda)
    with pytest.raises(RuntimeError, match="Ainda não há leitura guardada .* não foi possível ler agora: Page.goto: "):
        await sigaa.ler()

    sigaa.falhas = {}
    lida = await sigaa.ler()
    sigaa.falhas = dict.fromkeys(onde, queda)
    resposta = await sigaa.ler()
    assert resposta["lido_em"] == lida["lido_em"]
    assert resposta["erro"] == "Page.goto: net::ERR_CONNECTION_TIMED_OUT"
    assert "nao_lido" not in resposta


async def test_pedido_de_login_sobe_e_o_que_foi_lido_fica(sigaa):
    sigaa.falhas = {"portal": AuthenticationRequiredError("entrar")}
    with pytest.raises(AuthenticationRequiredError):
        await sigaa.ler()
    sigaa.falhas = {"frequencia": AuthenticationRequiredError("entrar")}
    with pytest.raises(AuthenticationRequiredError):
        await sigaa.ler()
    assert estado.ler_conta(estado.codigo_conta("usuario.exemplo", sigaa.mgr.preferred_matricula))["semestres"]


async def test_limite_de_tempo_no_meio(sigaa, monkeypatch):
    sigaa.turmas = [turma(), turma("AB00002", "Outra"), turma("AB00003", "Mais uma")]
    lida = await sigaa.ler()

    sigaa.secoes = {"arquivos": [arquivo()]}
    sigaa.demora = {"Outra/tarefas": 30}
    monkeypatch.setattr(nv, "LIMITE_S", 0.5)
    resposta = await sigaa.ler()
    assert resposta["erro"].startswith("passou do limite")
    assert [(n.get("turma"), n["secao"]) for n in resposta["nao_lido"]] == [
        ("Outra", "todas"),
        ("Mais uma", "todas"),
        (None, "aptos"),
        (None, "diploma"),
    ]
    assert _titulos(resposta) == ["Lista 5"], "o que já tinha sido lido está guardado"
    assert resposta["lido_em"] == lida["lido_em"]
    assert not sigaa.mgr.lock.locked()


async def test_semestre_novo_e_novidade_e_o_antigo_se_cala(sigaa):
    sigaa.secoes = {"arquivos": [arquivo()]}
    await sigaa.ler()
    novos = [nota("AB00009", "Nova", "2030.2"), turma("AB00009", "Nova", "2030.2")]
    sigaa.notas, sigaa.turmas = [novos[0], nota(resultado="BOM")], [novos[1], turma()]

    resposta = await sigaa.ler()
    assert resposta["semestre"] == "2030.2" and resposta["primeira_leitura"] is True
    assert [(n["tipo"], n["turma"]) for n in resposta["novidades"]] == [("turma", "Nova")]
    assert "Exemplo/todas" not in sigaa.paginas

    antigo = await sigaa.ler(semestre="2030/1")
    assert antigo["semestre"] == "2030.1"
    assert [(n["tipo"], n["agora"]) for n in antigo["novidades"]] == [("conceito", "BOM")]
    assert (await sigaa.ler())["semestre"] == "2030.2"


async def test_ler_semestre_antigo_pela_primeira_vez_nao_cria_novidade(sigaa):
    sigaa.notas, sigaa.turmas = [nota(), nota("AB00000", "Velha", "2029.4")], [turma(), turma("AB00000", "Velha", "2029.4")]
    await sigaa.ler()
    resposta = await sigaa.ler(semestre="2029.4")
    assert resposta["primeira_leitura"] is True and resposta["total_novidades"] == 0
    assert (await sigaa.ler())["semestre"] == "2030.1"


async def test_semestre_inexistente_e_todos(sigaa):
    resposta = await sigaa.ler(semestre="2028.2")
    assert resposta["semestres_disponiveis"] == ["2030.1"] and "novidades" not in resposta
    with pytest.raises(ValueError, match="um semestre por vez"):
        await sigaa.ler(semestre="todos")


async def test_cada_conta_tem_o_seu_estado(sigaa):
    await sigaa.ler()
    sigaa.secoes = {"arquivos": [arquivo()]}
    sigaa.mgr._username = "outra.pessoa"
    assert (await sigaa.ler())["primeira_leitura"] is True
    sigaa.mgr._username = "usuario.exemplo"
    assert _titulos(await sigaa.ler()) == ["Lista 5"]


# ----------------------------------------------------------------------------------------------- diploma
async def test_diploma_status_que_muda_e_pedidos_novos(sigaa):
    assert (await sigaa.ler())["total_novidades"] == 0
    sigaa.pedidos = [pedido(status="VALIDADO"), pedido("05/03/2030 às 10:00"), pedido("06/03/2030 às 11:00", "")]
    resposta = await sigaa.ler()
    base = {"tipo": "diploma", "visto_em": "2030-03-20 14:00"}
    assert resposta["novidades"] == [
        {**base, "pedido": "02/03/2030 às 09:15", "antes": "AGUARDANDO ANÁLISE", "agora": "VALIDADO"},
        {**base, "pedido": "05/03/2030 às 10:00", "agora": "AGUARDANDO ANÁLISE"},
        {**base, "pedido": "06/03/2030 às 11:00"},
    ]
    assert (await sigaa.ler(desde=resposta["lido_em"]))["total_novidades"] == 0


async def test_lista_de_aptos_publicada_e_novidade(sigaa):
    fechada = sigaa.aptos
    await sigaa.ler()
    sigaa.aptos = {"publicada": True, "na_lista": False, "aviso": "Confira no SIGAA."}
    assert (await sigaa.ler())["novidades"] == [{"tipo": "aptos", "visto_em": "2030-03-20 14:00", **sigaa.aptos}]
    sigaa.aptos = {"publicada": True, "na_lista": True, "dados": {"Situação": "APTO"}}
    resposta = await sigaa.ler()
    assert resposta["novidades"][0] == {"tipo": "aptos", "visto_em": "2030-03-20 15:00", **sigaa.aptos}
    sigaa.aptos = fechada
    assert (await sigaa.ler(desde=resposta["lido_em"]))["total_novidades"] == 0


async def test_incluir_diploma_falso_nao_abre_nem_mostra_o_diploma(sigaa):
    await sigaa.ler()
    sigaa.pedidos = [pedido(status="VALIDADO")]
    assert (await sigaa.ler())["total_novidades"] == 1
    assert (await sigaa.ler(incluir_diploma=False))["total_novidades"] == 0
    assert not {"aptos", "diploma"} & set(sigaa.paginas)
    assert (await sigaa.ler())["total_novidades"] == 1


async def test_pedidos_de_diploma_que_voltam_vazios(sigaa):
    sigaa.pedidos = []
    assert "nao_lido" not in await sigaa.ler(), "o aluno pode não ter nenhum pedido"
    sigaa.pedidos = [pedido()]
    resposta = await sigaa.ler()
    assert [n["pedido"] for n in resposta["novidades"]] == ["02/03/2030 às 09:15"]

    desde, sigaa.pedidos = resposta["lido_em"], []
    resposta = await sigaa.ler(desde=desde)
    falha = {"secao": "diploma", "motivo": "a lista de pedidos veio vazia, mas já tinha pedidos"}
    assert resposta["nao_lido"] == [falha] and resposta["total_novidades"] == 0
    sigaa.pedidos = [pedido()]
    resposta = await sigaa.ler(desde=desde)
    assert "nao_lido" not in resposta and resposta["total_novidades"] == 0, "o estado antigo ficou guardado"


async def test_parte_do_diploma_que_falha_e_lida_depois_sem_reler_o_semestre(sigaa):
    sigaa.falhas = {"aptos": TimeoutError("tempo esgotado")}
    resposta = await sigaa.ler()
    assert resposta["nao_lido"] == [{"secao": "aptos", "motivo": "tempo esgotado"}]
    assert resposta["lido_em"] == "2030-03-20 13:00", "o semestre foi lido por inteiro"

    sigaa.falhas = {}
    assert "nao_lido" not in await sigaa.ler(horas=0.1, idade_maxima_min=60)
    assert sigaa.paginas == ["portal", "aptos", "diploma"]
    await sigaa.ler(horas=0.1, idade_maxima_min=60)
    assert sigaa.paginas == []


async def test_queda_antes_do_diploma_nao_perde_o_semestre(sigaa, monkeypatch):
    await sigaa.ler()
    sigaa.secoes = {"arquivos": [arquivo()]}

    async def portal(**opcoes):
        if "frequencia" in sigaa.paginas:
            raise RuntimeError("SIGAA fora do ar")
        return await sigaa.portal(**opcoes)

    monkeypatch.setattr(nv, "ensure_authenticated_portal", portal)
    resposta = await sigaa.ler()
    assert _titulos(resposta) == ["Lista 5"] and resposta["lido_em"] == "2030-03-20 14:00"
    assert resposta["erro"] == "SIGAA fora do ar"
    assert [n["secao"] for n in resposta["nao_lido"]] == ["aptos", "diploma"]


async def test_lido_em_nao_fica_antes_da_novidade_do_diploma(sigaa, monkeypatch):
    await sigaa.ler()

    async def tres_minutos_depois(ctx=None, session=None):
        sigaa.hora += timedelta(minutes=3)
        return [pedido(status="VALIDADO")]

    monkeypatch.setattr(nv, "ler_pedidos_unlocked", tres_minutos_depois)
    resposta = await sigaa.ler()
    assert resposta["lido_em"] == "2030-03-20 14:03" and resposta["total_novidades"] == 1
    assert (await sigaa.ler(desde=resposta["lido_em"]))["total_novidades"] == 0


# ---------------------------------------------------------------------------- páginas do SIGAA simulado
@pytest.fixture
def uma_turma(sigaa_simulado, tmp_path, monkeypatch):
    """The real flows over the invented pages of ``tests/sigaa_falso.py``: one turma with one notice."""
    monkeypatch.setattr(settings, "storage_state_path", tmp_path / "storage_state.json")
    monkeypatch.setattr(estado, "agora", lambda: datetime(2030, 9, 10, 12, 0))
    monkeypatch.setattr("sigaa_mcp.rede._ESPERAS_S", (0, 0))
    sigaa_simulado.turmas = sigaa_simulado.turmas[:1]
    com_diploma(sigaa_simulado)
    return sigaa_simulado


async def test_paginas_abertas_numa_leitura_completa(uma_turma):
    leitura = "portal boletim turmas turma noticias arquivos tarefas questionarios avaliacoes frequencia".split()
    diploma = ["portal", "aptos", "pedidos"]
    resposta = await chamar("consultar_novidades")
    assert uma_turma.abertas == [*leitura, "noticias", "noticia", *diploma]
    [novo] = resposta["novidades"]
    assert (novo["titulo"], novo["texto"]) == ("Aviso 1", "Texto completo do aviso.")
    assert "nao_lido" not in resposta and resposta["lido_em"] == "2030-09-10 12:00"

    uma_turma.abertas.clear()
    assert await chamar("consultar_novidades") and uma_turma.abertas == []
    await chamar("consultar_novidades", idade_maxima_min=0)
    assert uma_turma.abertas == [*leitura, *diploma], "sem aviso novo, nenhum texto é aberto"


async def test_texto_do_aviso_so_e_cortado_quando_passa_do_limite(uma_turma):
    for tamanho, final in ((nv.MAX_TEXTO, "a"), (nv.MAX_TEXTO + 1, f"… [cortado, {nv.MAX_TEXTO + 1} caracteres]")):
        uma_turma.texto_noticia = "a" * tamanho
        estado.caminho().unlink(missing_ok=True)
        [novo] = (await chamar("consultar_novidades", incluir_diploma=False))["novidades"]
        assert novo["texto"].startswith("a" * nv.MAX_TEXTO) and novo["texto"].endswith(final), tamanho


async def test_uma_recusa_em_qualquer_pagina_nao_muda_a_resposta(uma_turma):
    esperada = await chamar("consultar_novidades")
    for tela in dict.fromkeys(uma_turma.abertas):
        estado.caminho().unlink()  # each time a first reading, which opens every page
        uma_turma.recusas[tela] = 1
        assert await chamar("consultar_novidades") == esperada, tela
        assert uma_turma.recusas[tela] == 0, tela


async def test_turma_sempre_recusada_fica_como_nao_lida_e_nao_perde_nada(uma_turma):
    def arquivos(resposta):
        return [n["turma"] for n in resposta["novidades"] if n["tipo"] == "arquivo"]

    uma_turma.turmas.append(Turma("2030.2", "AB00002", "EXEMPLO B", "B2"))
    await chamar("consultar_novidades")

    uma_turma.itens["arquivos"] = ["Lista 5"]
    uma_turma.recusas["turma"] = 3  # every try of the first turma; the second one opens
    resposta = await chamar("consultar_novidades", idade_maxima_min=0)
    [falha] = resposta["nao_lido"]
    assert (falha["turma"], falha["secao"]) == ("EXEMPLO A", "todas")
    assert falha["motivo"].startswith("O SIGAA não respondeu em 3 tentativas (net::ERR_CONNECTION_REFUSED).")
    assert arquivos(resposta) == ["EXEMPLO B"]

    resposta = await chamar("consultar_novidades", idade_maxima_min=0)
    assert "nao_lido" not in resposta and arquivos(resposta) == ["EXEMPLO B", "EXEMPLO A"]


@pytest.mark.parametrize(
    "problema, motivo",
    [
        ({"expira_em": "noticia"}, "a sessão do SIGAA expirou"),
        ({"falhas": {"noticia"}}, "tempo esgotado"),
        ({"sem_link": True}, "aviso sem link para abrir"),
    ],
)
async def test_texto_de_aviso_que_nao_abre_e_relatado(uma_turma, problema, motivo):
    for nome, valor in problema.items():
        setattr(uma_turma, nome, valor)
    resposta = await chamar("consultar_novidades", incluir_diploma=False)
    assert resposta["nao_lido"] == [
        {"turma": "EXEMPLO A", "secao": "noticias", "motivo": f"Texto de 'Aviso 1': {motivo}"}
    ]
    [novo] = resposta["novidades"]
    assert novo["texto_nao_lido"] is True and "texto" not in novo


async def test_ferramenta_pede_login_e_explica_erros(sigaa):
    from server import invalidate_response_cache, mcp

    sigaa.falhas = {"portal": AuthenticationRequiredError("Sessão do SIGAA não autenticada.")}
    await invalidate_response_cache()
    async with Client(mcp) as client:
        cartao = await client.call_tool("consultar_novidades", {})
        assert json.loads(cartao.content[0].text)["autenticado"] is False
        with pytest.raises(Exception, match="Não entendi 'desde' = 'ontem'. Use 'AAAA-MM-DD HH:MM'"):
            await client.call_tool("consultar_novidades", {"desde": "ontem"})
        sigaa.falhas = {"portal": RuntimeError("SIGAA fora do ar")}
        with pytest.raises(Exception, match="Ainda não há leitura guardada"):
            await client.call_tool("consultar_novidades", {})
        sigaa.falhas = {}
        lida = await client.call_tool("consultar_novidades", {})
        assert json.loads(lida.content[0].text)["semestre"] == "2030.1" and lida.structured_content is None
