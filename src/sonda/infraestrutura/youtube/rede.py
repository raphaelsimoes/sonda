"""Explica em português as falhas de rede ao falar com o Google.

A mensagem nunca repete o texto do erro original: ele pode trazer endereço ou token.
"""

import socket
import ssl

import httplib2
import requests
from google.auth.exceptions import TransportError

ERROS_DE_REDE = (
    ssl.SSLError,
    ConnectionError,
    TimeoutError,
    socket.gaierror,
    httplib2.HttpLib2Error,
    requests.exceptions.RequestException,
    TransportError,
)

MENSAGEM_DE_CERTIFICADO = (
    "Não consegui falar com o Google: o certificado de segurança da conexão não foi aceito, "
    "mesmo depois de eu usar também os certificados do Windows. Isso costuma ser um antivírus "
    "que inspeciona conexões seguras (Norton, por exemplo) ou uma rede de empresa ou escola. "
    "Veja se o antivírus tem uma opção de proteção de HTTPS ou de e-mail e web para pausar ou "
    "excluir esta conexão, ou tente outra rede, como o hotspot do celular. "
    "O que já estava guardado continua guardado."
)
MENSAGEM_DE_CONEXAO = (
    "Não consegui falar com o Google. Confira a internet e tente de novo. "
    "O que já estava guardado continua guardado."
)


def explicar_erro_de_rede(erro: BaseException) -> str | None:
    """Devolve a mensagem para falhas de rede, ou None se o erro for de outro tipo."""
    if not isinstance(erro, ERROS_DE_REDE):
        return None
    if _tem_problema_de_certificado(erro):
        return MENSAGEM_DE_CERTIFICADO
    return MENSAGEM_DE_CONEXAO


def _tem_problema_de_certificado(erro: BaseException | None) -> bool:
    """Procura o erro de certificado na cadeia de causas (cada biblioteca embrulha o anterior)."""
    vistos: set[int] = set()
    while erro is not None and id(erro) not in vistos:
        if isinstance(erro, ssl.SSLCertVerificationError):
            return True
        vistos.add(id(erro))
        erro = erro.__cause__ or erro.__context__
    return False
