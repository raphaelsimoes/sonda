from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import pytest

from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.aplicacao.ver_funil import ver_funil
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Video
from sonda.dominio.tipo_video import TipoVideo

DIAS = [date(2026, 11, 25) + timedelta(days=i) for i in range(9)]  # 25/11 a 03/12
INICIO, FIM = DIAS[0], DIAS[-1]


class _Alcance:
    def __init__(self, linhas: Sequence[AlcanceDiario], dias: Sequence[date] = DIAS) -> None:
        self._linhas, self._dias = list(linhas), set(dias)

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("ver nunca grava")

    def carregar(self) -> list[AlcanceDiario]:
        return list(self._linhas)


class _Desempenho:
    def __init__(self, guardado: dict[tuple[date, date], list[DesempenhoVideo]] | None = None):
        self._guardado = guardado or {}
        self.pedidos: list[tuple[date, date]] = []

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None:
        raise AssertionError("ver nunca grava")

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        self.pedidos.append((inicio, fim))
        return self._guardado.get((inicio, fim))


class _Titulos:
    def __init__(self, titulos: dict[str, str], erro: Exception | None = None) -> None:
        self._titulos, self._erro = titulos, erro
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        if self._erro:
            raise self._erro
        return [
            Video(i, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, t, "Canal")
            for i, t in self._titulos.items()
            if i in ids
        ]


def _imp(video: str, impressoes: int, ctr: float = 0.0, dia: date = FIM) -> AlcanceDiario:
    return AlcanceDiario(dia, video, impressoes, ctr)


def _des(video: str, views: int) -> DesempenhoVideo:
    return DesempenhoVideo(video, views, 20, 61.5, 43.25, 1)


def _desempenho(*videos: DesempenhoVideo) -> _Desempenho:
    return _Desempenho({(INICIO, FIM): list(videos)})


def test_junta_alcance_e_desempenho_do_mesmo_video() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 200, 0.05)]),
        _desempenho(_des("a", 30)),
        _Titulos({"a": "Lovecraft"}),
        dias=28,
    )

    (video,) = painel.videos
    assert video.titulo == "Lovecraft"
    assert (video.alcance.impressoes, video.alcance.cliques) == (200, 10)  # type: ignore[union-attr]
    assert video.desempenho == _des("a", 30)


def test_usa_o_limite_de_poucos_dados_informado() -> None:
    padrao = ver_funil(_Alcance([_imp("a", 150)]), _desempenho(_des("a", 3)), _Titulos({}), dias=28)
    maior = ver_funil(
        _Alcance([_imp("a", 150)]), _desempenho(_des("a", 3)), _Titulos({}), dias=28,
        limite_poucos_dados=200,
    )

    assert padrao.videos[0].alcance.poucos_dados is False  # type: ignore[union-attr]
    assert maior.videos[0].alcance.poucos_dados is True  # type: ignore[union-attr]


def test_busca_o_desempenho_do_mesmo_periodo_do_alcance() -> None:
    desempenho = _desempenho()

    painel = ver_funil(_Alcance([_imp("a", 5)]), desempenho, _Titulos({}), dias=28)

    assert desempenho.pedidos == [(INICIO, FIM)]
    assert (painel.inicio, painel.fim) == (INICIO, FIM)


def test_video_com_views_mas_sem_impressoes_aparece_sem_alcance() -> None:
    painel = ver_funil(
        _Alcance([]), _desempenho(_des("a", 30)), _Titulos({"a": "Lovecraft"}), dias=28
    )

    (video,) = painel.videos
    assert video.alcance is None
    assert video.desempenho == _des("a", 30)


def test_video_com_impressoes_mas_sem_views_aparece_sem_desempenho_no_fim() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 500), _imp("b", 10)]),
        _desempenho(_des("b", 3)),
        _Titulos({"a": "A", "b": "B"}),
        dias=28,
    )

    assert [v.titulo for v in painel.videos] == ["B", "A"]  # com views primeiro
    assert painel.videos[1].desempenho is None


def test_ordena_por_views_decrescente() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 1), _imp("b", 1)]),
        _desempenho(_des("a", 5), _des("b", 50)),
        _Titulos({"a": "A", "b": "B"}),
        dias=28,
    )

    assert [v.titulo for v in painel.videos] == ["B", "A"]


def test_sem_desempenho_baixado_mostra_so_o_alcance_e_avisa() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 200)]), _Desempenho(), _Titulos({"a": "Lovecraft"}), dias=28
    )

    assert painel.desempenho_baixado is False
    (video,) = painel.videos
    assert video.desempenho is None
    assert video.alcance is not None


def test_com_desempenho_baixado_o_painel_diz_isso() -> None:
    painel = ver_funil(_Alcance([_imp("a", 200)]), _desempenho(), _Titulos({}), dias=28)

    assert painel.desempenho_baixado is True


def test_sem_alcance_guardado_manda_baixar_e_nao_chama_a_api() -> None:
    titulos = _Titulos({})

    with pytest.raises(SemAlcanceGuardado, match="canal baixar-ctr"):
        ver_funil(_Alcance([], dias=[]), _Desempenho(), titulos, dias=28)

    assert titulos.pedidos == []


def test_pede_os_titulos_de_uma_vez_com_os_videos_dos_dois_lados() -> None:
    titulos = _Titulos({"a": "A", "b": "B"})

    ver_funil(_Alcance([_imp("a", 5)]), _desempenho(_des("b", 5)), titulos, dias=28)

    assert [sorted(p) for p in titulos.pedidos] == [["a", "b"]]


def test_sem_nenhum_video_nao_chama_a_api_de_titulos() -> None:
    titulos = _Titulos({})

    painel = ver_funil(_Alcance([]), _desempenho(), titulos, dias=28)

    assert painel.videos == []
    assert titulos.pedidos == []


def test_falha_nos_titulos_mostra_os_numeros_com_o_id() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 5)]),
        _desempenho(_des("a", 5)),
        _Titulos({}, erro=ErroSonda("sem chave")),
        dias=28,
    )

    assert painel.titulos_disponiveis is False
    assert painel.videos[0].titulo == "a"


def test_video_que_a_data_api_nao_conhece_vira_indisponivel_com_o_id() -> None:
    painel = ver_funil(_Alcance([_imp("a", 5)]), _desempenho(), _Titulos({}), dias=28)

    assert painel.videos[0].titulo == "Vídeo indisponível (a)"


def test_diz_desde_quando_houve_impressoes() -> None:
    painel = ver_funil(
        _Alcance([_imp("a", 5, dia=date(2026, 12, 1))]), _desempenho(), _Titulos({}), dias=28
    )

    assert painel.primeiro_dia_com_impressoes == date(2026, 12, 1)
