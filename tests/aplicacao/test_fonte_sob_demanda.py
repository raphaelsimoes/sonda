from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from sonda.aplicacao.fonte_sob_demanda import FonteDetalhesSobDemanda
from sonda.aplicacao.ver_alcance import ver_alcance
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Video
from sonda.dominio.tipo_video import TipoVideo


class _FonteReal:
    def __init__(self) -> None:
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        return [
            Video(i, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, f"T-{i}", "C")
            for i in ids
        ]


def test_nao_monta_a_fonte_enquanto_ninguem_pede_titulos() -> None:
    montagens: list[int] = []

    FonteDetalhesSobDemanda(lambda: montagens.append(1) or _FonteReal())

    assert montagens == []


def test_monta_uma_vez_so_e_reaproveita_nos_pedidos_seguintes() -> None:
    montagens: list[int] = []
    real = _FonteReal()
    fonte = FonteDetalhesSobDemanda(lambda: montagens.append(1) or real)

    fonte.videos_por_ids(["a"])
    fonte.videos_por_ids(["b"])

    assert len(montagens) == 1
    assert real.pedidos == [["a"], ["b"]]


def test_se_a_montagem_falhar_o_erro_sobe_e_o_proximo_pedido_tenta_de_novo() -> None:
    tentativas: list[int] = []

    def montar() -> _FonteReal:
        tentativas.append(1)
        raise ErroSonda("Sem chave da Data API")

    fonte = FonteDetalhesSobDemanda(montar)

    for _ in range(2):
        with pytest.raises(ErroSonda, match="Sem chave"):
            fonte.videos_por_ids(["a"])

    assert len(tentativas) == 2


class _RepositorioFalso:
    def __init__(self, linhas: list[AlcanceDiario], dias: set[date] | None = None) -> None:
        self._linhas = linhas
        self._dias = dias if dias is not None else {l.dia for l in linhas}

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("ver nunca grava")

    def carregar(self) -> list[AlcanceDiario]:
        return list(self._linhas)


def _sem_chave() -> _FonteReal:
    raise ErroSonda("Sem chave da Data API")


def test_sem_chave_os_numeros_aparecem_do_mesmo_jeito_so_sem_titulos() -> None:
    dia = date(2026, 12, 3)
    repositorio = _RepositorioFalso([AlcanceDiario(dia, "a", 30, 0.1)])

    painel = ver_alcance(repositorio, FonteDetalhesSobDemanda(_sem_chave), dias=28)

    assert painel.titulos_disponiveis is False
    assert painel.videos[0].titulo == "a"
    assert painel.videos[0].resumo.cliques == 3


def test_sem_nenhum_video_na_janela_a_chave_nem_chega_a_ser_lida() -> None:
    montagens: list[int] = []
    repositorio = _RepositorioFalso([], dias={date(2026, 12, 3)})
    fonte = FonteDetalhesSobDemanda(lambda: montagens.append(1) or _FonteReal())

    ver_alcance(repositorio, fonte, dias=28)

    assert montagens == []
