from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import pytest

from sonda.aplicacao.baixar_retencao import baixar_retencao
from sonda.aplicacao.escolher_video import SemDesempenhoGuardado
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.aplicacao.ver_retencao import ver_retencao
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Video
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.dominio.tipo_video import TipoVideo

DIAS = {date(2026, 11, 25) + timedelta(days=i) for i in range(9)}  # 25/11 a 03/12
INICIO, FIM = date(2026, 11, 25), date(2026, 12, 3)
CURVA = CurvaDeRetencao("a", [PontoDeRetencao(0.5, 0.8, 0.5), PontoDeRetencao(1.0, 0.4, None)])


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

    def retencao_do_video(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao:
        self.pedidos.append((video_id, inicio, fim))
        return CurvaDeRetencao(video_id, CURVA.pontos)


class _Repositorio:
    def __init__(self, guardadas: dict[tuple[str, date, date], CurvaDeRetencao] | None = None):
        self.guardadas = guardadas or {}

    def guardar(self, inicio: date, fim: date, curva: CurvaDeRetencao) -> None:
        self.guardadas[(curva.video_id, inicio, fim)] = curva

    def carregar(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao | None:
        return self.guardadas.get((video_id, inicio, fim))


class _Titulos:
    def __init__(self, video: Video | None = None, erro: Exception | None = None) -> None:
        self._video, self._erro = video, erro
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        if self._erro:
            raise self._erro
        return [self._video] if self._video else []


def _video(video_id: str = "a", duracao: timedelta | None = timedelta(minutes=13)) -> Video:
    return Video(video_id, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, "Lovecraft", "C", duracao)


# --- baixar_retencao ------------------------------------------------------


def test_baixa_o_video_pedido_no_periodo_do_alcance_e_guarda() -> None:
    fonte, repo = _Fonte(), _Repositorio()

    resultado = baixar_retencao(_Alcance(), _Desempenho(None), fonte, repo, dias=28, video_id="x")

    assert fonte.pedidos == [("x", INICIO, FIM)]
    assert ("x", INICIO, FIM) in repo.guardadas
    assert (resultado.video_id, resultado.inicio, resultado.fim, resultado.pontos) == ("x", INICIO, FIM, 2)


def test_sem_video_escolhe_o_mais_visto_do_funil() -> None:
    fonte = _Fonte()
    desempenho = _Desempenho([_des("b", 50), _des("a", 5)])

    resultado = baixar_retencao(_Alcance(), desempenho, fonte, _Repositorio(), dias=28, video_id=None)

    assert resultado.video_id == "b"
    assert fonte.pedidos == [("b", INICIO, FIM)]


def test_sem_video_e_sem_desempenho_baixado_manda_baixar_o_desempenho() -> None:
    with pytest.raises(SemDesempenhoGuardado, match="baixar-desempenho --dias 28"):
        baixar_retencao(_Alcance(), _Desempenho(None), _Fonte(), _Repositorio(), dias=28, video_id=None)


def test_sem_video_e_com_funil_vazio_tambem_manda_baixar_o_desempenho() -> None:
    with pytest.raises(SemDesempenhoGuardado):
        baixar_retencao(_Alcance(), _Desempenho([]), _Fonte(), _Repositorio(), dias=28, video_id=None)


def test_sem_alcance_guardado_nao_consulta_a_api() -> None:
    fonte = _Fonte()

    with pytest.raises(SemAlcanceGuardado):
        baixar_retencao(_Alcance(set()), _Desempenho(None), fonte, _Repositorio(), dias=28, video_id="x")

    assert fonte.pedidos == []


# --- ver_retencao ---------------------------------------------------------


def test_junta_titulo_duracao_e_curva_do_video() -> None:
    repo = _Repositorio({("a", INICIO, FIM): CURVA})

    painel = ver_retencao(_Alcance(), _Desempenho(None), repo, _Titulos(_video()), dias=28, video_id="a")

    assert painel.titulo == "Lovecraft"
    assert painel.duracao == timedelta(minutes=13)
    assert painel.curva == CURVA
    assert (painel.inicio, painel.fim) == (INICIO, FIM)


def test_sem_video_usa_o_mais_visto() -> None:
    repo = _Repositorio({("b", INICIO, FIM): CurvaDeRetencao("b", CURVA.pontos)})

    painel = ver_retencao(
        _Alcance(), _Desempenho([_des("b", 9)]), repo, _Titulos(_video("b")), dias=28, video_id=None
    )

    assert painel.video_id == "b"


def test_curva_nao_baixada_vem_como_none() -> None:
    painel = ver_retencao(_Alcance(), _Desempenho(None), _Repositorio(), _Titulos(_video()), dias=28, video_id="a")

    assert painel.curva is None


def test_falha_nos_titulos_mostra_o_id_e_sem_duracao() -> None:
    titulos = _Titulos(erro=ErroSonda("sem chave"))

    painel = ver_retencao(_Alcance(), _Desempenho(None), _Repositorio(), titulos, dias=28, video_id="a")

    assert painel.titulo == "a"
    assert painel.duracao is None
    assert painel.titulos_disponiveis is False


def test_video_que_a_data_api_nao_conhece_vira_indisponivel() -> None:
    painel = ver_retencao(_Alcance(), _Desempenho(None), _Repositorio(), _Titulos(None), dias=28, video_id="a")

    assert painel.titulo == "Vídeo indisponível (a)"
    assert painel.duracao is None


def test_ver_sem_alcance_guardado_manda_baixar_e_nao_chama_a_api() -> None:
    titulos = _Titulos(_video())

    with pytest.raises(SemAlcanceGuardado):
        ver_retencao(_Alcance(set()), _Desempenho(None), _Repositorio(), titulos, dias=28, video_id="a")

    assert titulos.pedidos == []
