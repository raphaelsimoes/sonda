import gzip
import json
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import httplib2
import pytest
from googleapiclient.errors import HttpError

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.relatorio_lote import RelatorioGerado
from sonda.infraestrutura.youtube.relatorios_em_lote import (
    ErroReportingApi,
    RelatoriosEmLote,
    baixador_da_sessao,
)


def _erro_http(status: int, motivo: str) -> HttpError:
    corpo = {"error": {"code": status, "message": motivo, "errors": [{"reason": motivo}]}}
    url = "https://youtubereporting.googleapis.com/v1/jobs?access_token=ya29.Segredo"
    return HttpError(httplib2.Response({"status": status}), json.dumps(corpo).encode(), url)


class _Requisicao:
    def __init__(self, resposta: Any) -> None:
        self._resposta = resposta

    def execute(self) -> Any:
        if isinstance(self._resposta, Exception):
            raise self._resposta
        return self._resposta


class _Recurso:
    """Imita servico.jobs(): .list(**p) e .create(body=...), com páginas em sequência."""

    def __init__(
        self,
        nome: str,
        respostas: list[Any],
        chamadas: list[tuple[str, str, dict]],
        reports: list[Any] | None = None,
    ):
        self._nome, self._respostas, self._chamadas = nome, respostas, chamadas
        self._reports = reports or []

    def list(self, **parametros: Any) -> _Requisicao:
        self._chamadas.append((self._nome, "list", parametros))
        return _Requisicao(self._respostas.pop(0))

    def create(self, **parametros: Any) -> _Requisicao:
        self._chamadas.append((self._nome, "create", parametros))
        return _Requisicao(self._respostas.pop(0))

    def reports(self) -> "_Recurso":
        return _Recurso("jobs.reports", self._reports, self._chamadas)


class ServicoFalso:
    def __init__(self, **respostas_por_recurso: list[Any]) -> None:
        self.chamadas: list[tuple[str, str, dict]] = []
        self._respostas = respostas_por_recurso

    def reportTypes(self) -> _Recurso:  # noqa: N802 (nome do googleapiclient)
        return _Recurso("reportTypes", self._respostas["reportTypes"], self.chamadas)

    def jobs(self) -> _Recurso:
        return _Recurso(
            "jobs", self._respostas.get("jobs", []), self.chamadas, self._respostas.get("reports")
        )


def test_tipos_disponiveis_junta_todas_as_paginas() -> None:
    servico = ServicoFalso(
        reportTypes=[
            {"reportTypes": [{"id": "a"}, {"id": "b"}], "nextPageToken": "p2"},
            {"reportTypes": [{"id": "c"}]},
        ]
    )

    assert RelatoriosEmLote(servico).tipos_disponiveis() == ["a", "b", "c"]
    assert servico.chamadas[1][2]["pageToken"] == "p2"


def test_sem_nenhum_tipo_a_lista_vem_vazia() -> None:
    assert RelatoriosEmLote(ServicoFalso(reportTypes=[{}])).tipos_disponiveis() == []


def test_jobs_do_tipo_filtra_pelo_tipo_e_segue_as_paginas() -> None:
    servico = ServicoFalso(
        jobs=[
            {
                "jobs": [
                    {"id": "j1", "reportTypeId": "channel_reach_basic_a1"},
                    {"id": "j2", "reportTypeId": "channel_basic_a3"},
                ],
                "nextPageToken": "p2",
            },
            {"jobs": [{"id": "j3", "reportTypeId": "channel_reach_basic_a1"}]},
        ]
    )

    ids = RelatoriosEmLote(servico).jobs_do_tipo("channel_reach_basic_a1")

    assert ids == ["j1", "j3"]


def test_criar_job_manda_tipo_e_nome_e_devolve_o_id() -> None:
    servico = ServicoFalso(jobs=[{"id": "job-123", "reportTypeId": "t", "name": "n"}])

    job_id = RelatoriosEmLote(servico).criar_job("channel_reach_basic_a1", "Sonda: alcance")

    assert job_id == "job-123"
    assert servico.chamadas == [
        (
            "jobs",
            "create",
            {"body": {"reportTypeId": "channel_reach_basic_a1", "name": "Sonda: alcance"}},
        )
    ]


def test_api_desativada_diz_para_ativar_a_reporting_api() -> None:
    servico = ServicoFalso(reportTypes=[_erro_http(403, "accessNotConfigured")])

    with pytest.raises(ErroReportingApi, match="YouTube Reporting API"):
        RelatoriosEmLote(servico).tipos_disponiveis()


def test_outros_erros_dizem_o_status_e_nunca_mostram_o_token() -> None:
    servico = ServicoFalso(jobs=[_erro_http(400, "badRequest")])

    with pytest.raises(ErroReportingApi, match="400") as erro:
        RelatoriosEmLote(servico).jobs_do_tipo("t")

    assert "ya29" not in str(erro.value)
    assert erro.value.__cause__ is None


def _item_de_relatorio(inicio: str, fim: str, criado: str) -> dict[str, str]:
    return {
        "id": "r",
        "jobId": "job-1",
        "startTime": inicio,
        "endTime": fim,
        "createTime": criado,
        "downloadUrl": "https://youtubereporting.googleapis.com/v1/media/x",
    }


def test_relatorios_do_job_le_os_horarios_junta_paginas_e_pede_pelo_job() -> None:
    servico = ServicoFalso(
        reports=[
            {
                "reports": [
                    _item_de_relatorio(
                        "2026-12-02T08:00:00Z", "2026-12-03T08:00:00Z", "2026-12-03T20:15:30.123Z"
                    )
                ],
                "nextPageToken": "p2",
            },
            {
                "reports": [
                    _item_de_relatorio(
                        "2026-12-03T08:00:00Z", "2026-12-04T08:00:00Z", "2026-12-04T20:00:00Z"
                    )
                ]
            },
        ]
    )

    relatorios = RelatoriosEmLote(servico).relatorios_do_job("job-1")

    assert [r.inicio for r in relatorios] == [
        datetime(2026, 12, 2, 8, tzinfo=UTC),
        datetime(2026, 12, 3, 8, tzinfo=UTC),
    ]
    assert relatorios[0].fim == datetime(2026, 12, 3, 8, tzinfo=UTC)
    assert relatorios[0].pronto_em.tzinfo is not None
    assert [c[2]["jobId"] for c in servico.chamadas] == ["job-1", "job-1"]
    assert servico.chamadas[1][2]["pageToken"] == "p2"


def test_job_sem_relatorios_ainda_devolve_lista_vazia() -> None:
    assert RelatoriosEmLote(ServicoFalso(reports=[{}])).relatorios_do_job("job-1") == []


def test_relatorios_do_job_guarda_o_endereco_do_arquivo() -> None:
    servico = ServicoFalso(
        reports=[
            {
                "reports": [
                    _item_de_relatorio(
                        "2026-12-03T08:00:00Z", "2026-12-04T08:00:00Z", "2026-12-04T20:00:00Z"
                    )
                ]
            }
        ]
    )

    [relatorio] = RelatoriosEmLote(servico).relatorios_do_job("job-1")

    assert relatorio.endereco == "https://youtubereporting.googleapis.com/v1/media/x"


# --- baixar o conteúdo de um relatório -------------------------------------------------

CSV = (
    "date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
    "20261203,UCcanal,video_aaaaa,19,0\n"
)


def _relatorio_com_endereco(endereco: str = "https://exemplo/arquivo") -> RelatorioGerado:
    return RelatorioGerado(
        inicio=datetime(2026, 12, 3, 8, tzinfo=UTC),
        fim=datetime(2026, 12, 4, 8, tzinfo=UTC),
        pronto_em=datetime(2026, 12, 4, 20, tzinfo=UTC),
        endereco=endereco,
    )


def _com_baixador(baixador: Any) -> RelatoriosEmLote:
    return RelatoriosEmLote(ServicoFalso(), baixador=baixador)


def test_baixar_le_o_csv_pelo_endereco_do_relatorio() -> None:
    pedidos: list[str] = []

    def baixador(endereco: str) -> bytes:
        pedidos.append(endereco)
        return CSV.encode()

    linhas = _com_baixador(baixador).baixar(_relatorio_com_endereco("https://exemplo/a"))

    assert pedidos == ["https://exemplo/a"]
    assert linhas == [AlcanceDiario(date(2026, 12, 3), "video_aaaaa", 19, 0.0)]


def test_baixar_descompacta_quando_o_arquivo_vem_em_gzip() -> None:
    linhas = _com_baixador(lambda endereco: gzip.compress(CSV.encode())).baixar(
        _relatorio_com_endereco()
    )

    assert [linha.video_id for linha in linhas] == ["video_aaaaa"]


def test_baixar_arquivo_vazio_devolve_lista_vazia() -> None:
    assert _com_baixador(lambda endereco: b"").baixar(_relatorio_com_endereco()) == []


def test_baixar_sem_baixador_explica_em_vez_de_quebrar() -> None:
    with pytest.raises(ErroReportingApi, match="baixar"):
        RelatoriosEmLote(ServicoFalso()).baixar(_relatorio_com_endereco())


class _SessaoFalsa:
    def __init__(self, status: int, conteudo: bytes = b"") -> None:
        self._status, self._conteudo = status, conteudo
        self.pedidos: list[str] = []

    def get(self, endereco: str, timeout: float) -> Any:
        self.pedidos.append(endereco)
        return SimpleNamespace(status_code=self._status, content=self._conteudo)


def test_baixador_da_sessao_devolve_o_conteudo_quando_da_certo() -> None:
    sessao = _SessaoFalsa(200, b"abc")

    assert baixador_da_sessao(sessao)("https://exemplo/a") == b"abc"
    assert sessao.pedidos == ["https://exemplo/a"]


def test_baixador_da_sessao_com_erro_diz_o_status_sem_mostrar_o_endereco() -> None:
    sessao = _SessaoFalsa(403)

    with pytest.raises(ErroReportingApi, match="403") as erro:
        baixador_da_sessao(sessao)("https://exemplo/segredo?token=ya29.Segredo")

    assert "ya29" not in str(erro.value)
    assert "exemplo" not in str(erro.value)
