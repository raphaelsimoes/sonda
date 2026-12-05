import socket
import ssl

import httplib2
import pytest
import requests
from google.auth.exceptions import TransportError

from sonda.infraestrutura.youtube.rede import explicar_erro_de_rede


def _certificado() -> ssl.SSLCertVerificationError:
    return ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED ya29.Segredo")


def test_certificado_nao_confiavel_aponta_antivirus_e_diz_o_que_o_app_ja_tentou() -> None:
    mensagem = explicar_erro_de_rede(_certificado())

    assert mensagem is not None
    assert "certificado" in mensagem
    assert "antivírus" in mensagem
    assert "certificados do Windows" in mensagem  # o que o app já tentou
    assert "outra rede" in mensagem  # continua como plano B
    assert "ya29" not in mensagem


def test_acha_o_certificado_mesmo_embrulhado_por_outras_bibliotecas() -> None:
    try:
        try:
            raise _certificado()
        except ssl.SSLError as causa:
            raise requests.exceptions.SSLError("falhou") from causa
    except requests.exceptions.SSLError as embrulhado:
        try:
            raise TransportError("falhou") from embrulhado
        except TransportError as erro:
            mensagem = explicar_erro_de_rede(erro)

    assert mensagem is not None
    assert "certificado" in mensagem


@pytest.mark.parametrize(
    "erro",
    [
        ConnectionError("sem rota"),
        TimeoutError("demorou"),
        socket.gaierror("sem DNS"),
        httplib2.ServerNotFoundError("sem servidor"),
        TransportError("falhou"),
        requests.exceptions.ConnectionError("caiu"),
    ],
)
def test_outras_falhas_de_rede_pedem_para_conferir_a_internet(erro: Exception) -> None:
    mensagem = explicar_erro_de_rede(erro)

    assert mensagem is not None
    assert "internet" in mensagem
    assert "certificado" not in mensagem


@pytest.mark.parametrize("erro", [ValueError("x"), FileNotFoundError("x"), KeyError("x")])
def test_erro_que_nao_e_de_rede_nao_e_explicado(erro: Exception) -> None:
    assert explicar_erro_de_rede(erro) is None


def test_a_mensagem_nunca_repete_o_texto_do_erro() -> None:
    mensagem = explicar_erro_de_rede(_certificado())

    assert mensagem is not None
    assert "ya29" not in mensagem
