import json
from datetime import date
from typing import Any

import httplib2
import pytest
from googleapiclient.errors import HttpError

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.infraestrutura.youtube.analytics_api import AnalyticsApi, ErroAnalyticsApi

CABECALHOS = [
    {"name": nome}
    for nome in (
        "video",
        "views",
        "estimatedMinutesWatched",
        "averageViewDuration",
        "averageViewPercentage",
        "subscribersGained",
    )
]


def _erro_http(status: int, motivo: str) -> HttpError:
    corpo = {"error": {"code": status, "message": motivo, "errors": [{"reason": motivo}]}}
    url = "https://youtubeanalytics.googleapis.com/v2/reports?access_token=ya29.Segredo"
    return HttpError(httplib2.Response({"status": status}), json.dumps(corpo).encode(), url)


class _Requisicao:
    def __init__(self, resposta: Any) -> None:
        self._resposta = resposta

    def execute(self) -> Any:
        if isinstance(self._resposta, Exception):
            raise self._resposta
        return self._resposta


class ServicoFalso:
    """Imita servico.reports().query(**parametros)."""

    def __init__(self, resposta: Any) -> None:
        self.consultas: list[dict[str, Any]] = []
        self._resposta = resposta

    def reports(self) -> "ServicoFalso":
        return self

    def query(self, **parametros: Any) -> _Requisicao:
        self.consultas.append(parametros)
        return _Requisicao(self._resposta)


def test_pede_as_metricas_por_video_do_periodo_ordenadas_por_views() -> None:
    servico = ServicoFalso({"columnHeaders": CABECALHOS, "rows": []})

    AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert servico.consultas[0] == {
        "ids": "channel==MINE",
        "startDate": "2026-11-06",
        "endDate": "2026-12-03",
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,"
        "averageViewPercentage,subscribersGained",
        "dimensions": "video",
        "sort": "-views",
        "maxResults": 200,
    }


class ServicoPorConsulta(ServicoFalso):
    """Responde conforme a consulta: a do tipo de um vídeo (com `filters`) tem resposta própria.

    `tipos` é uma resposta única para todos os vídeos ou um dict {video_id: resposta}.
    """

    def __init__(self, principal: Any, tipos: Any) -> None:
        super().__init__(principal)
        self._tipos = tipos

    def query(self, **parametros: Any) -> _Requisicao:
        self.consultas.append(parametros)
        if "filters" not in parametros:
            return _Requisicao(self._resposta)
        if isinstance(self._tipos, dict):
            return _Requisicao(self._tipos[parametros["filters"].removeprefix("video==")])
        return _Requisicao(self._tipos)


def _principal() -> dict[str, Any]:
    return {
        "columnHeaders": CABECALHOS,
        "rows": [["abc", 120, 300, 150.5, 42.25, 3], ["def", 8, 10, 15.0, 90.0, 0]],
    }


def _tipo(codigo: str) -> dict[str, Any]:
    return {
        "columnHeaders": [{"name": "creatorContentType"}, {"name": "views"}],
        "rows": [[codigo, 1]],
    }


def test_pergunta_o_tipo_de_cada_video_numa_consulta_propria() -> None:
    servico = ServicoPorConsulta(_principal(), {"abc": _tipo("videoOnDemand"), "def": _tipo("shorts")})

    videos = AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert [(v.video_id, v.tipo) for v in videos] == [("abc", "VIDEO_ON_DEMAND"), ("def", "SHORTS")]
    assert servico.consultas[1:] == [
        {
            "ids": "channel==MINE",
            "startDate": "2026-11-06",
            "endDate": "2026-12-03",
            "metrics": "views",
            "dimensions": "creatorContentType",
            "filters": f"video=={video}",
        }
        for video in ("abc", "def")
    ]


def test_traduz_os_outros_codigos_de_tipo_e_mantem_o_desconhecido_como_veio() -> None:
    servico = ServicoPorConsulta(_principal(), {"abc": _tipo("liveStream"), "def": _tipo("novidade")})

    videos = AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert [v.tipo for v in videos] == ["LIVE_STREAM", "novidade"]


def test_consulta_de_tipo_recusada_deixa_so_aquele_video_sem_tipo() -> None:
    servico = ServicoPorConsulta(_principal(), {"abc": _erro_http(400, "badRequest"), "def": _tipo("shorts")})

    videos = AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert [(v.video_id, v.views, v.tipo) for v in videos] == [("abc", 120, None), ("def", 8, "SHORTS")]


def test_resposta_de_tipo_sem_linhas_deixa_o_tipo_desconhecido() -> None:
    vazia = {"columnHeaders": [{"name": "creatorContentType"}, {"name": "views"}]}

    videos = AnalyticsApi(ServicoPorConsulta(_principal(), {"abc": vazia, "def": vazia})).desempenho_por_video(
        date(2026, 11, 6), date(2026, 12, 3)
    )

    assert {v.tipo for v in videos} == {None}


def test_so_pergunta_o_tipo_dos_videos_com_views() -> None:
    principal = {
        "columnHeaders": CABECALHOS,
        "rows": [["abc", 120, 300, 150.5, 42.25, 3], ["zero", 0, 0, 0.0, 0.0, 0]],
    }
    servico = ServicoPorConsulta(principal, {"abc": _tipo("shorts")})

    videos = AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert len(servico.consultas) == 2
    assert [v.tipo for v in videos] == ["SHORTS", None]


def test_sem_videos_nao_pergunta_o_tipo() -> None:
    servico = ServicoFalso({"columnHeaders": CABECALHOS, "rows": []})

    AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert len(servico.consultas) == 1


def test_le_cada_linha_pelo_nome_da_coluna() -> None:
    resposta = {
        "columnHeaders": CABECALHOS,
        "rows": [["abc", 120, 300, 150.5, 42.25, 3], ["def", 8, 10, 75.0, 30.0, 0]],
    }

    videos = AnalyticsApi(ServicoPorConsulta(resposta, _erro_http(400, "badRequest"))).desempenho_por_video(
        date(2026, 11, 6), date(2026, 12, 3)
    )

    assert videos == [
        DesempenhoVideo("abc", views=120, minutos_assistidos=300, duracao_media=150.5,
                        percentual_medio=42.25, inscritos_ganhos=3),
        DesempenhoVideo("def", views=8, minutos_assistidos=10, duracao_media=75.0,
                        percentual_medio=30.0, inscritos_ganhos=0),
    ]


def test_ordem_das_colunas_na_resposta_nao_importa() -> None:
    resposta = {
        "columnHeaders": [{"name": "views"}, {"name": "video"}] + CABECALHOS[2:],
        "rows": [[120, "abc", 300, 150.5, 42.25, 3]],
    }

    (video,) = AnalyticsApi(ServicoFalso(resposta)).desempenho_por_video(
        date(2026, 11, 6), date(2026, 12, 3)
    )

    assert (video.video_id, video.views) == ("abc", 120)


def test_periodo_sem_nenhum_video_devolve_lista_vazia() -> None:
    resposta = {"columnHeaders": CABECALHOS}  # a API omite "rows" quando não há dados

    assert AnalyticsApi(ServicoFalso(resposta)).desempenho_por_video(
        date(2026, 11, 6), date(2026, 12, 3)
    ) == []


def test_coluna_que_falta_na_resposta_vira_erro_claro() -> None:
    resposta = {"columnHeaders": CABECALHOS[:3], "rows": [["abc", 1, 2]]}

    with pytest.raises(ErroAnalyticsApi, match="averageViewDuration"):
        AnalyticsApi(ServicoFalso(resposta)).desempenho_por_video(
            date(2026, 11, 6), date(2026, 12, 3)
        )


def test_api_desativada_diz_onde_ativar() -> None:
    servico = ServicoFalso(_erro_http(403, "accessNotConfigured"))

    with pytest.raises(ErroAnalyticsApi, match="YouTube Analytics API não está ativada"):
        AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))


def test_outro_erro_http_mostra_so_status_e_motivo_sem_o_endereco() -> None:
    servico = ServicoFalso(_erro_http(400, "badRequest"))

    with pytest.raises(ErroAnalyticsApi) as erro:
        AnalyticsApi(servico).desempenho_por_video(date(2026, 11, 6), date(2026, 12, 3))

    assert "400" in str(erro.value)
    assert "Segredo" not in str(erro.value)
    assert "googleapis" not in str(erro.value)


# --- curva de retenção ----------------------------------------------------

CABECALHOS_RETENCAO = [
    {"name": nome}
    for nome in ("elapsedVideoTimeRatio", "audienceWatchRatio", "relativeRetentionPerformance")
]


def test_pede_a_retencao_de_um_so_video() -> None:
    servico = ServicoFalso({"columnHeaders": CABECALHOS_RETENCAO, "rows": []})

    AnalyticsApi(servico).retencao_do_video("abc", date(2026, 11, 6), date(2026, 12, 3))

    assert servico.consultas == [
        {
            "ids": "channel==MINE",
            "startDate": "2026-11-06",
            "endDate": "2026-12-03",
            "metrics": "audienceWatchRatio,relativeRetentionPerformance",
            "dimensions": "elapsedVideoTimeRatio",
            "filters": "video==abc",
        }
    ]


def test_le_os_pontos_da_curva_em_ordem() -> None:
    resposta = {
        "columnHeaders": CABECALHOS_RETENCAO,
        "rows": [[0.02, 0.95, 0.4], [0.01, 1.0, 0.5]],
    }

    curva = AnalyticsApi(ServicoFalso(resposta)).retencao_do_video(
        "abc", date(2026, 11, 6), date(2026, 12, 3)
    )

    assert curva.video_id == "abc"
    assert [(p.razao_do_video, p.audiencia, p.desempenho_relativo) for p in curva.pontos] == [
        (0.01, 1.0, 0.5),
        (0.02, 0.95, 0.4),
    ]


def test_retencao_sem_linhas_devolve_curva_vazia() -> None:
    resposta = {"columnHeaders": CABECALHOS_RETENCAO}

    curva = AnalyticsApi(ServicoFalso(resposta)).retencao_do_video(
        "abc", date(2026, 11, 6), date(2026, 12, 3)
    )

    assert curva.pontos == []


def test_retencao_sem_a_coluna_pedida_vira_erro_claro() -> None:
    resposta = {"columnHeaders": CABECALHOS_RETENCAO[:2], "rows": [[0.01, 1.0]]}

    with pytest.raises(ErroAnalyticsApi, match="relativeRetentionPerformance"):
        AnalyticsApi(ServicoFalso(resposta)).retencao_do_video(
            "abc", date(2026, 11, 6), date(2026, 12, 3)
        )


def test_retencao_com_erro_http_nao_mostra_o_endereco() -> None:
    servico = ServicoFalso(_erro_http(400, "badRequest"))

    with pytest.raises(ErroAnalyticsApi) as erro:
        AnalyticsApi(servico).retencao_do_video("abc", date(2026, 11, 6), date(2026, 12, 3))

    assert "Segredo" not in str(erro.value)


# --- fontes de tráfego ----------------------------------------------------

CABECALHOS_TRAFEGO = [
    {"name": nome} for nome in ("insightTrafficSourceType", "views", "estimatedMinutesWatched")
]


def test_pede_as_fontes_de_trafego_de_um_so_video() -> None:
    servico = ServicoFalso({"columnHeaders": CABECALHOS_TRAFEGO, "rows": []})

    AnalyticsApi(servico).trafego_do_video("abc", date(2026, 11, 6), date(2026, 12, 3))

    assert servico.consultas == [
        {
            "ids": "channel==MINE",
            "startDate": "2026-11-06",
            "endDate": "2026-12-03",
            "metrics": "views,estimatedMinutesWatched",
            "dimensions": "insightTrafficSourceType",
            "filters": "video==abc",
        }
    ]


def test_le_as_fontes_e_ordena_das_mais_vistas_para_as_menos() -> None:
    resposta = {
        "columnHeaders": CABECALHOS_TRAFEGO,
        "rows": [["SUBSCRIBER", 10, 30], ["YT_SEARCH", 50, 120], ["EXT_URL", 10, 5]],
    }

    trafego = AnalyticsApi(ServicoFalso(resposta)).trafego_do_video(
        "abc", date(2026, 11, 6), date(2026, 12, 3)
    )

    assert trafego.video_id == "abc"
    assert [(f.tipo, f.views, f.minutos_assistidos) for f in trafego.fontes] == [
        ("YT_SEARCH", 50, 120),
        ("EXT_URL", 10, 5),  # empate em views: ordem alfabética do tipo
        ("SUBSCRIBER", 10, 30),
    ]


def test_trafego_sem_linhas_devolve_lista_vazia() -> None:
    trafego = AnalyticsApi(ServicoFalso({"columnHeaders": CABECALHOS_TRAFEGO})).trafego_do_video(
        "abc", date(2026, 11, 6), date(2026, 12, 3)
    )

    assert trafego.fontes == []


def test_trafego_sem_a_coluna_pedida_vira_erro_claro() -> None:
    resposta = {"columnHeaders": CABECALHOS_TRAFEGO[:2], "rows": [["YT_SEARCH", 1]]}

    with pytest.raises(ErroAnalyticsApi, match="estimatedMinutesWatched"):
        AnalyticsApi(ServicoFalso(resposta)).trafego_do_video(
            "abc", date(2026, 11, 6), date(2026, 12, 3)
        )
