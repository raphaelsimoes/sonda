from collections.abc import Sequence
from datetime import date, timedelta

import pytest

from sonda.aplicacao.baixar_desempenho import baixar_desempenho
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo

DIAS = {date(2026, 11, 25) + timedelta(days=i) for i in range(9)}  # 25/11 a 03/12


class AlcanceFalso:
    def __init__(self, dias: set[date]) -> None:
        self._dias = dias

    def dias_baixados(self) -> set[date]:
        return self._dias

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("não deve gravar alcance")

    def carregar(self) -> list[AlcanceDiario]:
        raise AssertionError("não precisa das linhas, só dos dias")


class FonteFalsa:
    def __init__(self, videos: list[DesempenhoVideo]) -> None:
        self.pedidos: list[tuple[date, date]] = []
        self._videos = videos

    def desempenho_por_video(self, inicio: date, fim: date) -> list[DesempenhoVideo]:
        self.pedidos.append((inicio, fim))
        return self._videos


class RepositorioFalso:
    def __init__(self) -> None:
        self.guardado: dict[tuple[date, date], list[DesempenhoVideo]] = {}

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None:
        self.guardado[(inicio, fim)] = list(videos)

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        return self.guardado.get((inicio, fim))


def _video(video_id: str) -> DesempenhoVideo:
    return DesempenhoVideo(video_id, 10, 20, 61.5, 43.25, 1)


def test_baixa_o_mesmo_periodo_que_o_alcance_cobre_e_guarda() -> None:
    fonte, repositorio = FonteFalsa([_video("a"), _video("b")]), RepositorioFalso()

    resultado = baixar_desempenho(AlcanceFalso(DIAS), fonte, repositorio, dias=28)

    assert fonte.pedidos == [(date(2026, 11, 25), date(2026, 12, 3))]
    assert repositorio.guardado == {(date(2026, 11, 25), date(2026, 12, 3)): [_video("a"), _video("b")]}
    assert (resultado.inicio, resultado.fim, resultado.videos) == (
        date(2026, 11, 25),
        date(2026, 12, 3),
        2,
    )


def test_respeita_os_dias_pedidos() -> None:
    fonte = FonteFalsa([])

    baixar_desempenho(AlcanceFalso(DIAS), fonte, RepositorioFalso(), dias=7)

    assert fonte.pedidos == [(date(2026, 11, 27), date(2026, 12, 3))]


def test_sem_alcance_guardado_nao_consulta_a_api() -> None:
    fonte = FonteFalsa([])

    with pytest.raises(SemAlcanceGuardado):
        baixar_desempenho(AlcanceFalso(set()), fonte, RepositorioFalso(), dias=28)

    assert fonte.pedidos == []
