from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import pytest

from sonda.aplicacao.montar_relatorio_canal import montar_relatorio_canal
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.modelos import Video
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.dominio.tipo_video import TipoVideo

DIAS = [date(2026, 11, 25) + timedelta(days=i) for i in range(9)]  # 25/11 a 03/12
INICIO, FIM = DIAS[0], DIAS[-1]
AGORA = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)
CURVA = CurvaDeRetencao("a", [PontoDeRetencao(0.5, 0.8, 0.5)])
TRAFEGO = TrafegoDoVideo("a", [FonteDeTrafego("YT_SEARCH", 5, 3)])


class _Alcance:
    def __init__(self, linhas: Sequence[AlcanceDiario], dias: Sequence[date] = DIAS) -> None:
        self._linhas, self._dias = list(linhas), set(dias)

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("o relatório nunca grava")

    def carregar(self) -> list[AlcanceDiario]:
        return list(self._linhas)


class _Desempenho:
    def __init__(self, videos: list[DesempenhoVideo] | None) -> None:
        self._videos = videos

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None:
        raise AssertionError("o relatório nunca grava")

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        return self._videos if (inicio, fim) == (INICIO, FIM) else None


class _PorVideo:
    """Repositório de retenção ou de tráfego: devolve o que foi guardado para o vídeo."""

    def __init__(self, por_video: dict[str, object] | None = None) -> None:
        self._por_video = por_video or {}

    def guardar(self, *argumentos: object) -> None:
        raise AssertionError("o relatório nunca grava")

    def carregar(self, video_id: str, inicio: date, fim: date) -> object | None:
        return self._por_video.get(video_id) if (inicio, fim) == (INICIO, FIM) else None


class _Titulos:
    def __init__(self, videos: dict[str, Video] | None = None, erro: Exception | None = None):
        self._videos, self._erro = videos or {}, erro
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        if self._erro:
            raise self._erro
        return [v for i, v in self._videos.items() if i in ids]


def _imp(video: str, impressoes: int, ctr: float = 0.0, dia: date = FIM) -> AlcanceDiario:
    return AlcanceDiario(dia, video, impressoes, ctr)


def _des(video: str, views: int) -> DesempenhoVideo:
    return DesempenhoVideo(video, views, 20, 61.5, 43.25, 1)


def _video(video_id: str, titulo: str, minutos: int = 13) -> Video:
    return Video(video_id, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, titulo, "C", timedelta(minutes=minutos))


def _montar(
    alcance: _Alcance,
    desempenho: _Desempenho,
    titulos: _Titulos,
    retencao: _PorVideo | None = None,
    trafego: _PorVideo | None = None,
):
    return montar_relatorio_canal(
        alcance, desempenho, retencao or _PorVideo(), trafego or _PorVideo(), titulos, 28, AGORA
    )


def test_junta_titulo_duracao_funil_retencao_e_fontes_de_cada_video() -> None:
    relatorio = _montar(
        _Alcance([_imp("a", 200, 0.05)]),
        _Desempenho([_des("a", 30)]),
        _Titulos({"a": _video("a", "Lovecraft")}),
        _PorVideo({"a": CURVA}),
        _PorVideo({"a": TRAFEGO}),
    )

    (video,) = relatorio.videos
    assert (video.video_id, video.titulo, video.duracao) == ("a", "Lovecraft", timedelta(minutes=13))
    assert (video.alcance.impressoes, video.alcance.cliques) == (200, 10)  # type: ignore[union-attr]
    assert video.desempenho == _des("a", 30)
    assert video.retencao == CURVA
    assert video.trafego == TRAFEGO
    assert (relatorio.gerado_em, relatorio.inicio, relatorio.fim) == (AGORA, INICIO, FIM)


def test_usa_o_limite_de_poucos_dados_informado() -> None:
    relatorio = montar_relatorio_canal(
        _Alcance([_imp("a", 150)]), _Desempenho([_des("a", 3)]), _PorVideo(), _PorVideo(),
        _Titulos({"a": _video("a", "A")}), 28, AGORA, limite_poucos_dados=200,
    )

    assert relatorio.videos[0].alcance.poucos_dados is True  # type: ignore[union-attr]


def test_ordena_por_views_e_traz_video_so_com_impressoes_no_fim() -> None:
    relatorio = _montar(
        _Alcance([_imp("a", 500), _imp("b", 10), _imp("c", 1)]),
        _Desempenho([_des("c", 3), _des("b", 50)]),
        _Titulos({i: _video(i, i.upper()) for i in "abc"}),
    )

    assert [v.video_id for v in relatorio.videos] == ["b", "c", "a"]


def test_retencao_e_fontes_nao_baixadas_vem_como_none() -> None:
    relatorio = _montar(
        _Alcance([_imp("a", 5)]), _Desempenho([_des("a", 1)]), _Titulos({"a": _video("a", "A")})
    )

    assert relatorio.videos[0].retencao is None
    assert relatorio.videos[0].trafego is None


def test_sem_desempenho_baixado_traz_so_o_alcance_e_diz_isso() -> None:
    relatorio = _montar(_Alcance([_imp("a", 5)]), _Desempenho(None), _Titulos({"a": _video("a", "A")}))

    assert relatorio.desempenho_baixado is False
    assert relatorio.videos[0].desempenho is None


def test_pede_os_titulos_de_uma_vez_e_so_se_houver_videos() -> None:
    titulos = _Titulos({"a": _video("a", "A"), "b": _video("b", "B")})
    _montar(_Alcance([_imp("a", 5)]), _Desempenho([_des("b", 5)]), titulos)
    vazio = _Titulos()
    _montar(_Alcance([]), _Desempenho([]), vazio)

    assert [sorted(p) for p in titulos.pedidos] == [["a", "b"]]
    assert vazio.pedidos == []


def test_falha_nos_titulos_mostra_id_e_sem_duracao() -> None:
    relatorio = _montar(
        _Alcance([_imp("a", 5)]), _Desempenho([_des("a", 1)]), _Titulos(erro=ErroSonda("sem chave"))
    )

    assert relatorio.titulos_disponiveis is False
    assert (relatorio.videos[0].titulo, relatorio.videos[0].duracao) == ("a", None)


def test_video_desconhecido_da_data_api_vira_indisponivel() -> None:
    relatorio = _montar(_Alcance([_imp("a", 5)]), _Desempenho([]), _Titulos())

    assert relatorio.videos[0].titulo == "Vídeo indisponível (a)"


def test_diz_desde_quando_houve_impressoes() -> None:
    relatorio = _montar(
        _Alcance([_imp("a", 5, dia=date(2026, 12, 1))]), _Desempenho([]), _Titulos({"a": _video("a", "A")})
    )

    assert relatorio.primeiro_dia_com_impressoes == date(2026, 12, 1)


def test_sem_alcance_guardado_manda_baixar_e_nao_chama_a_data_api() -> None:
    titulos = _Titulos()

    with pytest.raises(SemAlcanceGuardado, match="canal baixar-ctr"):
        _montar(_Alcance([], dias=[]), _Desempenho(None), titulos)

    assert titulos.pedidos == []
