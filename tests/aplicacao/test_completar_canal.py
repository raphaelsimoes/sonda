from datetime import date

import pytest

from sonda.aplicacao.atualizar_canal import LIMITE_DE_VIDEOS
from sonda.aplicacao.completar_canal import completar_canal
from sonda.aplicacao.escolher_video import SemDesempenhoGuardado
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao

INICIO, FIM = date(2026, 12, 1), date(2026, 12, 3)


class _Analytics:
    def __init__(self, falha_em: dict[str, str] | None = None) -> None:
        self._falha_em = falha_em or {}
        self.desempenho: list[object] = []
        self.retencao: list[str] = []
        self.trafego: list[str] = []

    def desempenho_por_video(self, inicio: date, fim: date) -> list[DesempenhoVideo]:
        self.desempenho.append((inicio, fim))
        return []

    def retencao_do_video(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao:
        self.retencao.append(video_id)
        if f"retenção:{video_id}" in self._falha_em:
            raise ErroSonda(self._falha_em[f"retenção:{video_id}"])
        return CurvaDeRetencao(video_id, [PontoDeRetencao(0.5, 0.5, None)])

    def trafego_do_video(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo:
        self.trafego.append(video_id)
        if f"fontes:{video_id}" in self._falha_em:
            raise ErroSonda(self._falha_em[f"fontes:{video_id}"])
        return TrafegoDoVideo(video_id, [FonteDeTrafego("YT_SEARCH", 1, 1)])


class _Alcance:
    def __init__(self, dias: set[date]) -> None:
        self._dias = dias

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, *a: object) -> None:
        raise AssertionError("tentar de novo nunca baixa alcance")

    def carregar(self) -> list[object]:
        raise AssertionError


class _Desempenho:
    def __init__(self, videos: list[DesempenhoVideo] | None) -> None:
        self._videos = videos

    def guardar(self, *a: object) -> None:
        raise AssertionError("tentar de novo nunca baixa desempenho")

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        return self._videos


class _PorVideo:
    """Retenção ou tráfego: devolve o que já estava guardado e guarda o que chegar."""

    def __init__(self, ja_tem: set[str]) -> None:
        self.guardado = {(v, INICIO, FIM): object() for v in ja_tem}

    def guardar(self, inicio: date, fim: date, valor: object) -> None:
        self.guardado[(valor.video_id, inicio, fim)] = valor  # type: ignore[attr-defined]

    def carregar(self, video_id: str, inicio: date, fim: date) -> object | None:
        return self.guardado.get((video_id, inicio, fim))


def _des(video_id: str, views: int) -> DesempenhoVideo:
    return DesempenhoVideo(video_id, views, 1, 1.0, 1.0, 0)


def _completar(
    analytics: _Analytics,
    videos: list[DesempenhoVideo] | None,
    com_retencao: set[str] = frozenset(),  # type: ignore[assignment]
    com_fontes: set[str] = frozenset(),  # type: ignore[assignment]
    limite: int = LIMITE_DE_VIDEOS,
    dias_guardados: set[date] | None = None,
    mensagens: list[str] | None = None,
):  # type: ignore[no-untyped-def]
    guardados = {date(2026, 12, d) for d in (1, 2, 3)} if dias_guardados is None else dias_guardados
    retencao, trafego = _PorVideo(set(com_retencao)), _PorVideo(set(com_fontes))
    resultado = completar_canal(
        analytics, _Alcance(guardados), _Desempenho(videos), retencao, trafego, 28,
        (mensagens if mensagens is not None else []).append, limite,
    )
    return resultado, retencao, trafego


def test_baixa_so_o_que_falta_de_cada_video() -> None:
    analytics = _Analytics()

    resultado, retencao, trafego = _completar(
        analytics, [_des("a", 50), _des("b", 5)], com_retencao={"a"}
    )

    assert analytics.retencao == ["b"]  # a já tinha a curva
    assert analytics.trafego == ["a", "b"]
    assert (resultado.videos, resultado.retencoes, resultado.fontes) == (2, 1, 2)
    assert ("b", INICIO, FIM) in retencao.guardado and ("a", INICIO, FIM) in trafego.guardado


def test_nao_chama_o_desempenho_nem_o_alcance() -> None:
    analytics = _Analytics()

    _completar(analytics, [_des("a", 5)])

    assert analytics.desempenho == []  # o alcance e o desempenho fakes explodem se forem usados


def test_com_tudo_completo_nao_baixa_nada_e_conta_os_completos() -> None:
    analytics = _Analytics()

    resultado, *_ = _completar(
        analytics, [_des("a", 50), _des("b", 5)], com_retencao={"a", "b"}, com_fontes={"a", "b"}
    )

    assert analytics.retencao == [] and analytics.trafego == []
    assert (resultado.videos, resultado.ja_completos) == (0, 2)


def test_falha_num_video_nao_derruba_os_outros_e_fica_registrada() -> None:
    analytics = _Analytics({"retenção:a": "sem dados"})

    resultado, *_ = _completar(analytics, [_des("a", 50), _des("b", 5)])

    assert (resultado.retencoes, resultado.fontes) == (1, 2)
    assert [(f.etapa, f.video_id, f.mensagem) for f in resultado.falhas] == [
        ("retenção", "a", "sem dados")
    ]


def test_respeita_o_limite_dos_mais_vistos_e_conta_os_que_ficaram_de_fora() -> None:
    analytics = _Analytics()

    resultado, *_ = _completar(analytics, [_des("a", 5), _des("b", 50), _des("c", 1)], limite=2)

    assert analytics.retencao == ["b", "a"]
    assert resultado.videos_fora_do_limite == 1


def test_sem_alcance_guardado_explica() -> None:
    with pytest.raises(SemAlcanceGuardado):
        _completar(_Analytics(), [_des("a", 5)], dias_guardados=set())


def test_sem_desempenho_guardado_manda_baixar_o_desempenho() -> None:
    with pytest.raises(SemDesempenhoGuardado, match="baixar-desempenho"):
        _completar(_Analytics(), None)


def test_avisa_o_andamento_so_dos_videos_que_vai_baixar() -> None:
    mensagens: list[str] = []

    _completar(
        _Analytics(), [_des("a", 50), _des("b", 5)], com_retencao={"a"}, com_fontes={"a"},
        mensagens=mensagens,
    )

    assert any("1 vídeo" in m for m in mensagens)
    assert any("1/1 b" in m for m in mensagens)
