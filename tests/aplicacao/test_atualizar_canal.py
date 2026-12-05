from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from sonda.aplicacao.atualizar_canal import LIMITE_DE_VIDEOS, atualizar_canal
from sonda.aplicacao.consultar_relatorios_alcance import SemJobDeAlcance
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.relatorio_lote import RelatorioGerado
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao


def _relatorio(dia: int) -> RelatorioGerado:
    return RelatorioGerado(
        datetime(2026, 12, dia, 8, tzinfo=UTC),
        datetime(2026, 12, dia + 1, 8, tzinfo=UTC),
        datetime(2026, 12, dia + 1, 20, tzinfo=UTC),
    )


class _Relatorios:
    """Jobs e download do alcance numa coisa só (como a RelatoriosEmLote real)."""

    def __init__(self, dias: list[int], com_job: bool = True) -> None:
        self._dias, self._com_job = dias, com_job

    def tipos_disponiveis(self) -> list[str]:
        raise AssertionError

    def jobs_do_tipo(self, tipo: str) -> list[str]:
        return ["job"] if self._com_job else []

    def criar_job(self, tipo: str, nome: str) -> str:
        raise AssertionError("atualizar nunca cria job")

    def relatorios_do_job(self, job_id: str) -> list[RelatorioGerado]:
        return [_relatorio(d) for d in self._dias]

    def baixar(self, relatorio: RelatorioGerado) -> list[AlcanceDiario]:
        return [AlcanceDiario(relatorio.inicio.date(), "a", 10, 0.0)]


class _Analytics:
    def __init__(self, videos: list[DesempenhoVideo], falha_em: dict[str, str] | None = None):
        self._videos = videos
        self._falha_em = falha_em or {}  # "retenção:id" ou "fontes:id" -> mensagem
        self.desempenho: list[tuple[date, date]] = []
        self.retencao: list[tuple[str, date, date]] = []
        self.trafego: list[tuple[str, date, date]] = []

    def desempenho_por_video(self, inicio: date, fim: date) -> list[DesempenhoVideo]:
        self.desempenho.append((inicio, fim))
        return self._videos

    def retencao_do_video(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao:
        self.retencao.append((video_id, inicio, fim))
        if f"retenção:{video_id}" in self._falha_em:
            raise ErroSonda(self._falha_em[f"retenção:{video_id}"])
        return CurvaDeRetencao(video_id, [PontoDeRetencao(0.5, 0.5, None)])

    def trafego_do_video(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo:
        self.trafego.append((video_id, inicio, fim))
        if f"fontes:{video_id}" in self._falha_em:
            raise ErroSonda(self._falha_em[f"fontes:{video_id}"])
        return TrafegoDoVideo(video_id, [FonteDeTrafego("YT_SEARCH", 1, 1)])


class _Alcance:
    def __init__(self) -> None:
        self.dias: set[date] = set()

    def dias_baixados(self) -> set[date]:
        return set(self.dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        self.dias.add(dia)

    def carregar(self) -> list[AlcanceDiario]:
        return []


class _Guardador:
    """Repositório de desempenho, retenção ou tráfego: só guarda e devolve."""

    def __init__(self) -> None:
        self.guardado: dict[tuple, object] = {}

    def guardar(self, inicio: date, fim: date, valor: object) -> None:
        chave = (getattr(valor, "video_id", None), inicio, fim)
        self.guardado[chave if hasattr(valor, "video_id") else (None, inicio, fim)] = valor

    def carregar(self, *chave: object) -> object | None:
        return self.guardado.get(chave if len(chave) == 3 else (None, *chave))


def _des(video_id: str, views: int) -> DesempenhoVideo:
    return DesempenhoVideo(video_id, views, 1, 1.0, 1.0, 0)


def _atualizar(
    analytics: _Analytics,
    dias: list[int] = [1, 2, 3],
    mensagens: list[str] | None = None,
    limite: int = LIMITE_DE_VIDEOS,
    com_job: bool = True,
):  # type: ignore[no-untyped-def]
    alcance, desempenho, retencao, trafego = _Alcance(), _Guardador(), _Guardador(), _Guardador()
    relatorios = _Relatorios(dias, com_job)
    resultado = atualizar_canal(
        relatorios, analytics, alcance, desempenho, retencao, trafego, 28,
        (mensagens if mensagens is not None else []).append, limite,
    )
    return resultado, alcance, desempenho, retencao, trafego


def test_roda_as_quatro_etapas_e_guarda_tudo() -> None:
    analytics = _Analytics([_des("a", 50), _des("b", 5)])

    resultado, alcance, desempenho, retencao, trafego = _atualizar(analytics)

    assert resultado.alcance.dias_novos == 3
    assert alcance.dias == {date(2026, 12, d) for d in (1, 2, 3)}
    assert resultado.desempenho.videos == 2
    assert (resultado.retencoes, resultado.fontes, resultado.videos) == (2, 2, 2)
    inicio, fim = date(2026, 12, 1), date(2026, 12, 3)
    assert set(retencao.guardado) == {("a", inicio, fim), ("b", inicio, fim)}
    assert set(trafego.guardado) == {("a", inicio, fim), ("b", inicio, fim)}
    assert resultado.falhas == []


def test_todas_as_etapas_usam_o_mesmo_periodo() -> None:
    analytics = _Analytics([_des("a", 5)])

    _atualizar(analytics)

    periodo = (date(2026, 12, 1), date(2026, 12, 3))
    assert analytics.desempenho == [periodo]
    assert analytics.retencao == [("a", *periodo)]
    assert analytics.trafego == [("a", *periodo)]


def test_limita_aos_mais_vistos_e_conta_os_que_ficaram_de_fora() -> None:
    analytics = _Analytics([_des("a", 5), _des("b", 50), _des("c", 1)])

    resultado, *_ = _atualizar(analytics, limite=2)

    assert [v for v, _, _ in analytics.retencao] == ["b", "a"]
    assert (resultado.videos, resultado.videos_fora_do_limite) == (2, 1)


def test_falha_num_video_nao_derruba_os_outros_e_fica_registrada() -> None:
    analytics = _Analytics(
        [_des("a", 50), _des("b", 5)], falha_em={"retenção:a": "sem dados", "fontes:b": "sem dados"}
    )

    resultado, *_ = _atualizar(analytics)

    assert (resultado.retencoes, resultado.fontes) == (1, 1)
    assert {(f.etapa, f.video_id, f.mensagem) for f in resultado.falhas} == {
        ("retenção", "a", "sem dados"),
        ("fontes de tráfego", "b", "sem dados"),
    }
    assert [v for v, _, _ in analytics.trafego] == ["a", "b"]  # a falha da retenção não pulou as fontes


def test_sem_job_do_alcance_para_antes_de_chamar_a_analytics() -> None:
    analytics = _Analytics([_des("a", 5)])

    with pytest.raises(SemJobDeAlcance):
        _atualizar(analytics, com_job=False)

    assert analytics.desempenho == []


def test_sem_nenhum_video_com_views_nao_baixa_retencao_nem_fontes() -> None:
    analytics = _Analytics([])

    resultado, *_ = _atualizar(analytics)

    assert (resultado.videos, resultado.retencoes, resultado.fontes) == (0, 0, 0)
    assert analytics.retencao == [] and analytics.trafego == []


def test_conta_um_dia_ja_guardado_como_nao_novo() -> None:
    analytics = _Analytics([])
    alcance, desempenho, retencao, trafego = _Alcance(), _Guardador(), _Guardador(), _Guardador()
    alcance.dias.add(date(2026, 12, 1))

    resultado = atualizar_canal(
        _Relatorios([1, 2]), analytics, alcance, desempenho, retencao, trafego, 28, lambda m: None
    )

    assert (resultado.alcance.dias_novos, resultado.alcance.dias_ja_guardados) == (1, 1)


def test_avisa_o_andamento_na_ordem() -> None:
    mensagens: list[str] = []

    _atualizar(_Analytics([_des("a", 5), _des("b", 1)]), mensagens=mensagens)

    ordem = [
        "impressões e CTR",
        "views",
        "retenção e fontes",
        "1/2",
        "2/2",
    ]
    posicoes = [next(i for i, m in enumerate(mensagens) if trecho in m) for trecho in ordem]
    assert posicoes == sorted(posicoes)
