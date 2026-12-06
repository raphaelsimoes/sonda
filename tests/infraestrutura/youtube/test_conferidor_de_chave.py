from typing import Any

import pytest

from sonda.aplicacao.configurar_app import ChaveInvalida
from sonda.infraestrutura.youtube.conferidor_de_chave import ConferidorDeChaveDataApi
from sonda.infraestrutura.youtube.transporte import CotaEsgotada, ErroDataApi


class TransporteFalso:
    def __init__(self, resposta: Any) -> None:
        self.chamadas: list[tuple[str, dict[str, Any]]] = []
        self._resposta = resposta

    def listar(self, recurso: str, **parametros: Any) -> dict[str, Any]:
        self.chamadas.append((recurso, parametros))
        if isinstance(self._resposta, Exception):
            raise self._resposta
        return self._resposta


def _conferidor(transporte: TransporteFalso, chaves: list[str] | None = None) -> ConferidorDeChaveDataApi:
    def fabricar(chave: str) -> TransporteFalso:
        if chaves is not None:
            chaves.append(chave)
        return transporte

    return ConferidorDeChaveDataApi(fabricar)


def test_testa_com_uma_consulta_barata_de_um_canal_publico() -> None:
    transporte = TransporteFalso({"items": [{"id": "UC"}]})
    chaves: list[str] = []

    _conferidor(transporte, chaves).conferir("AIzaDeTeste")

    assert chaves == ["AIzaDeTeste"]
    (recurso, parametros), = transporte.chamadas
    assert recurso == "channels" and parametros["part"] == "id" and parametros["id"].startswith("UC")


def test_chave_recusada_vira_orientacao_sem_repetir_a_chave() -> None:
    erro = ErroDataApi("Erro 400 na Data API: API key not valid. Please pass a valid API key.")

    with pytest.raises(ChaveInvalida) as capturado:
        _conferidor(TransporteFalso(erro)).conferir("AIzaSegredoQueNaoPodeAparecer")

    mensagem = str(capturado.value)
    assert "recusou a chave" in mensagem
    assert "YouTube Data API v3" in mensagem
    assert "AIzaSegredoQueNaoPodeAparecer" not in mensagem


def test_cota_esgotada_nao_e_culpa_da_chave() -> None:
    with pytest.raises(CotaEsgotada):
        _conferidor(TransporteFalso(CotaEsgotada("A cota diária da Data API acabou."))).conferir("AIza")
