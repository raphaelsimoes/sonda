from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from sonda.aplicacao.gerar_relatorio_canal import gerar_relatorio_canal
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.relatorio_canal import RelatorioCanal
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao

DIAS = {date(2026, 11, 25) + timedelta(days=i) for i in range(9)}
INICIO, FIM = date(2026, 11, 25), date(2026, 12, 3)
AGORA = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)


class _Alcance:
    def __init__(self, dias: set[date]) -> None:
        self._dias = dias

    def dias_baixados(self) -> set[date]:
        return self._dias

    def guardar_dia(self, *a: object) -> None:
        raise AssertionError

    def carregar(self) -> list[AlcanceDiario]:
        return [AlcanceDiario(FIM, "a", 200, 0.02), AlcanceDiario(FIM, "b", 100, 0.01)]


class _Desempenho:
    def __init__(self, baixado: bool) -> None:
        self._baixado = baixado

    def guardar(self, *a: object) -> None:
        raise AssertionError

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        return [DesempenhoVideo("a", 30, 1, 1.0, 1.0, 0)] if self._baixado else None


class _PorVideo:
    def __init__(self, completo: dict[str, object]) -> None:
        self._completo = completo

    def guardar(self, *a: object) -> None:
        raise AssertionError

    def carregar(self, video_id: str, inicio: date, fim: date) -> object | None:
        return self._completo.get(video_id)


class _SemTitulos:
    def videos_por_ids(self, ids: object) -> list[object]:
        return []


class _Gravador:
    def __init__(self) -> None:
        self.recebido: RelatorioCanal | None = None

    def gravar_canal(self, relatorio: RelatorioCanal) -> list[Path]:
        self.recebido = relatorio
        return [Path("canal.md"), Path("canal.csv")]


def _gerar(baixado: bool = True, retencao: dict | None = None, trafego: dict | None = None, dias: set[date] = DIAS):  # type: ignore[no-untyped-def]
    gravador = _Gravador()
    resultado = gerar_relatorio_canal(
        _Alcance(dias), _Desempenho(baixado), _PorVideo(retencao or {}), _PorVideo(trafego or {}),
        _SemTitulos(), gravador, 28, AGORA,
    )
    return resultado, gravador


def test_manda_gravar_o_relatorio_montado_e_devolve_os_caminhos() -> None:
    resultado, gravador = _gerar()

    assert resultado.caminhos == [Path("canal.md"), Path("canal.csv")]
    assert resultado.videos == 2
    assert gravador.recebido is not None and gravador.recebido.gerado_em == AGORA


def test_conta_o_que_falta_baixar() -> None:
    curva = CurvaDeRetencao("a", [PontoDeRetencao(0.5, 0.5, None)])
    fontes = TrafegoDoVideo("a", [FonteDeTrafego("YT_SEARCH", 1, 1)])

    sem_nada, _ = _gerar(baixado=False)
    com_a, _ = _gerar(baixado=True, retencao={"a": curva}, trafego={"a": fontes})

    assert sem_nada.pendencias == 1 + 2 * 2  # desempenho + (retenção e fontes) × 2 vídeos
    assert com_a.pendencias == 0  # b não teve views no período: não há o que baixar


def test_conta_pendencia_so_de_video_que_teve_views() -> None:
    resultado, _ = _gerar(baixado=True)

    assert resultado.pendencias == 2  # retenção e fontes do vídeo a; b está sem views


def test_repassa_o_limite_de_poucos_dados_ao_relatorio() -> None:
    gravador = _Gravador()

    gerar_relatorio_canal(
        _Alcance(DIAS), _Desempenho(True), _PorVideo({}), _PorVideo({}), _SemTitulos(), gravador,
        28, AGORA, limite_poucos_dados=500,
    )

    assert gravador.recebido is not None
    assert all(v.alcance.limite_poucos_dados == 500 for v in gravador.recebido.videos if v.alcance)


def test_sem_alcance_guardado_nao_grava_nada() -> None:
    gravador = _Gravador()

    with pytest.raises(SemAlcanceGuardado):
        gerar_relatorio_canal(
            _Alcance(set()), _Desempenho(False), _PorVideo({}), _PorVideo({}), _SemTitulos(), gravador, 28, AGORA
        )

    assert gravador.recebido is None
