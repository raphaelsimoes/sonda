import json
from typing import Any

import httplib2
import pytest
from googleapiclient.errors import HttpError

from sonda.infraestrutura.youtube.relatorios_em_lote import (
    ErroReportingApi,
    RelatoriosEmLote,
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

    def __init__(self, nome: str, respostas: list[Any], chamadas: list[tuple[str, str, dict]]):
        self._nome, self._respostas, self._chamadas = nome, list(respostas), chamadas

    def list(self, **parametros: Any) -> _Requisicao:
        self._chamadas.append((self._nome, "list", parametros))
        return _Requisicao(self._respostas.pop(0))

    def create(self, **parametros: Any) -> _Requisicao:
        self._chamadas.append((self._nome, "create", parametros))
        return _Requisicao(self._respostas.pop(0))


class ServicoFalso:
    def __init__(self, **respostas_por_recurso: list[Any]) -> None:
        self.chamadas: list[tuple[str, str, dict]] = []
        self._respostas = respostas_por_recurso

    def reportTypes(self) -> _Recurso:  # noqa: N802 (nome do googleapiclient)
        return _Recurso("reportTypes", self._respostas["reportTypes"], self.chamadas)

    def jobs(self) -> _Recurso:
        return _Recurso("jobs", self._respostas["jobs"], self.chamadas)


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
