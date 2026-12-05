from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import pytest

from sonda.aplicacao.baixar_trafego import baixar_trafego
from sonda.aplicacao.escolher_video import SemDesempenhoGuardado
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.aplicacao.ver_trafego import ver_trafego
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.modelos import Video
from sonda.dominio.tipo_video import TipoVideo

DIAS = {date(2026, 11, 25) + timedelta(days=i) for i in range(9)}  # 25/11 a 03/12
INICIO, FIM = date(2026, 11, 25), date(2026, 12, 3)
FONTES = [FonteDeTrafego("YT_SEARCH", 50, 120), FonteDeTrafego("EXT_URL", 5, 3)]


class _Alcance:
    def __init__(self, dias: set[date] = DIAS) -> None:
        self._dias = dias

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("não grava alcance")

    def carregar(self) -> list[AlcanceDiario]:
        raise AssertionError("não precisa das linhas")


def _des(video_id: str, views: int) -> DesempenhoVideo:
    return DesempenhoVideo(video_id, views, 1, 1.0, 1.0, 0)


class _Desempenho:
    def __init__(self, videos: list[DesempenhoVideo] | None) -> None:
        self._videos = videos

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None:
        raise AssertionError("não grava desempenho")

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        return self._videos if (inicio, fim) == (INICIO, FIM) else None


class _Fonte:
    def __init__(self) -> None:
        self.pedidos: list[tuple[str, date, date]] = []

    def trafego_do_video(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo:
        self.pedidos.append((video_id, inicio, fim))
        return TrafegoDoVideo(video_id, FONTES)


class _Repositorio:
    def __init__(self, guardados: dict[tuple[str, date, date], TrafegoDoVideo] | None = None):
        self.guardados = guardados or {}

    def guardar(self, inicio: date, fim: date, trafego: TrafegoDoVideo) -> None:
        self.guardados[(trafego.video_id, inicio, fim)] = trafego

    def carregar(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo | None:
        return self.guardados.get((video_id, inicio, fim))


class _Titulos:
    def __init__(self, titulos: dict[str, str] | None = None, erro: Exception | None = None):
        self._titulos, self._erro = titulos or {}, erro
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        if self._erro:
            raise self._erro
        return [
            Video(i, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, t, "C")
            for i, t in self._titulos.items()
            if i in ids
        ]


# --- baixar_trafego -------------------------------------------------------


def test_baixa_o_video_pedido_no_periodo_do_alcance_e_guarda() -> None:
    fonte, repo = _Fonte(), _Repositorio()

    resultado = baixar_trafego(_Alcance(), _Desempenho(None), fonte, repo, dias=28, video_id="x")

    assert fonte.pedidos == [("x", INICIO, FIM)]
    assert repo.guardados[("x", INICIO, FIM)] == TrafegoDoVideo("x", FONTES)
    assert (resultado.video_id, resultado.inicio, resultado.fim, resultado.fontes) == ("x", INICIO, FIM, 2)


def test_sem_video_escolhe_o_mais_visto_do_funil() -> None:
    fonte = _Fonte()

    resultado = baixar_trafego(
        _Alcance(), _Desempenho([_des("b", 50), _des("a", 5)]), fonte, _Repositorio(), dias=28, video_id=None
    )

    assert resultado.video_id == "b"


def test_sem_video_e_sem_desempenho_manda_baixar_o_desempenho() -> None:
    with pytest.raises(SemDesempenhoGuardado, match="baixar-desempenho --dias 28"):
        baixar_trafego(_Alcance(), _Desempenho(None), _Fonte(), _Repositorio(), dias=28, video_id=None)


def test_sem_alcance_guardado_nao_consulta_a_api() -> None:
    fonte = _Fonte()

    with pytest.raises(SemAlcanceGuardado):
        baixar_trafego(_Alcance(set()), _Desempenho(None), fonte, _Repositorio(), dias=28, video_id="x")

    assert fonte.pedidos == []


# --- ver_trafego ----------------------------------------------------------


def test_junta_titulo_e_fontes_do_video() -> None:
    repo = _Repositorio({("a", INICIO, FIM): TrafegoDoVideo("a", FONTES)})

    painel = ver_trafego(
        _Alcance(), _Desempenho(None), repo, _Titulos({"a": "Lovecraft"}), dias=28, video_id="a"
    )

    assert painel.titulo == "Lovecraft"
    assert painel.trafego == TrafegoDoVideo("a", FONTES)
    assert (painel.inicio, painel.fim) == (INICIO, FIM)


def test_ver_sem_video_usa_o_mais_visto() -> None:
    painel = ver_trafego(
        _Alcance(), _Desempenho([_des("b", 9)]), _Repositorio(), _Titulos({"b": "B"}), dias=28, video_id=None
    )

    assert painel.video_id == "b"


def test_nao_baixado_vem_como_none() -> None:
    painel = ver_trafego(_Alcance(), _Desempenho(None), _Repositorio(), _Titulos({"a": "A"}), dias=28, video_id="a")

    assert painel.trafego is None


def test_falha_nos_titulos_mostra_o_id() -> None:
    painel = ver_trafego(
        _Alcance(), _Desempenho(None), _Repositorio(), _Titulos(erro=ErroSonda("sem chave")), dias=28, video_id="a"
    )

    assert painel.titulo == "a"
    assert painel.titulos_disponiveis is False


def test_video_que_a_data_api_nao_conhece_vira_indisponivel() -> None:
    painel = ver_trafego(_Alcance(), _Desempenho(None), _Repositorio(), _Titulos(), dias=28, video_id="a")

    assert painel.titulo == "Vídeo indisponível (a)"


def test_ver_sem_alcance_guardado_nao_chama_a_data_api() -> None:
    titulos = _Titulos({"a": "A"})

    with pytest.raises(SemAlcanceGuardado):
        ver_trafego(_Alcance(set()), _Desempenho(None), _Repositorio(), titulos, dias=28, video_id="a")

    assert titulos.pedidos == []
