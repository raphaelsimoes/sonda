import json
from typing import Any

import httplib2
import pytest
from googleapiclient.errors import HttpError

from sonda.infraestrutura.youtube.transporte import CotaEsgotada, ErroDataApi, TransporteGoogle

URL_COM_CHAVE = "https://youtube.googleapis.com/youtube/v3/videos?key=AIzaSegredo"


def _erro_http(status: int, motivo: str) -> HttpError:
    corpo = {"error": {"code": status, "message": motivo, "errors": [{"reason": motivo}]}}
    return HttpError(httplib2.Response({"status": status}), json.dumps(corpo).encode(), URL_COM_CHAVE)


class _Requisicao:
    def __init__(self, resposta: dict[str, Any] | None = None, erro: Exception | None = None):
        self._resposta, self._erro = resposta, erro

    def execute(self) -> dict[str, Any]:
        if self._erro:
            raise self._erro
        assert self._resposta is not None
        return self._resposta


class ServicoFalso:
    """Imita o objeto do googleapiclient: servico.videos().list(**p).execute()."""

    def __init__(self, resposta: dict[str, Any] | None = None, erro: Exception | None = None):
        self._requisicao = _Requisicao(resposta, erro)
        self.chamadas: list[tuple[str, dict[str, Any]]] = []

    def __getattr__(self, recurso: str) -> Any:
        servico = self

        class _Recurso:
            def list(self, **parametros: Any) -> _Requisicao:
                servico.chamadas.append((recurso, parametros))
                return servico._requisicao

        return lambda: _Recurso()


def test_encaminha_recurso_e_parametros_e_devolve_o_json() -> None:
    servico = ServicoFalso(resposta={"items": []})
    resposta = TransporteGoogle(servico).listar("videos", part="snippet", id="v1")
    assert resposta == {"items": []}
    assert servico.chamadas == [("videos", {"part": "snippet", "id": "v1"})]


@pytest.mark.parametrize("motivo", ["quotaExceeded", "dailyLimitExceeded"])
def test_cota_esgotada_vira_erro_proprio(motivo: str) -> None:
    servico = ServicoFalso(erro=_erro_http(403, motivo))
    with pytest.raises(CotaEsgotada, match="cota"):
        TransporteGoogle(servico).listar("videos", id="v1")


def test_outros_erros_dizem_o_status() -> None:
    servico = ServicoFalso(erro=_erro_http(400, "badRequest"))
    with pytest.raises(ErroDataApi, match="400"):
        TransporteGoogle(servico).listar("videos", id="v1")


def test_mensagem_de_erro_nunca_mostra_a_chave() -> None:
    servico = ServicoFalso(erro=_erro_http(400, "badRequest"))
    with pytest.raises(ErroDataApi) as erro:
        TransporteGoogle(servico).listar("videos", id="v1")
    assert "AIzaSegredo" not in str(erro.value)
    assert erro.value.__cause__ is None


def test_resposta_de_erro_que_nao_e_json_tambem_vira_erro_data_api() -> None:
    html = b"<html><body>Bad Gateway</body></html>"
    erro = HttpError(httplib2.Response({"status": 502}), html, URL_COM_CHAVE)
    with pytest.raises(ErroDataApi, match="502"):
        TransporteGoogle(ServicoFalso(erro=erro)).listar("videos", id="v1")
