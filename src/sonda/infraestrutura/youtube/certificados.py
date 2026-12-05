"""Faz as chamadas ao Google confiarem também nos certificados que o Windows já aceita.

Antivírus com inspeção de HTTPS (Norton, por exemplo) reassina o tráfego com uma raiz própria,
instalada no Windows. O `ssl` do Python confia nela, mas `httplib2` (googleapiclient) e `requests`
(OAuth, downloads) usam o pacote do `certifi`, que não a conhece. Aqui o pacote do certifi ganha
os certificados do Windows. A verificação NUNCA é desligada: só aumenta quem é confiável, e só
o que o próprio Windows já confia.
"""

import os
import ssl
from collections.abc import Callable
from pathlib import Path
from typing import Any

import certifi
import httplib2

SERVER_AUTH = "1.3.6.1.5.5.7.3.1"
REPOSITORIOS_DO_WINDOWS = ("ROOT", "CA")

DoSistema = Callable[[], list[bytes]]


def certificados_do_windows(
    enumerar: Callable[[str], Any] | None = getattr(ssl, "enum_certificates", None),
) -> list[bytes]:
    """Certificados (DER) que o Windows aceita para autenticar servidores; vazio fora do Windows."""
    if enumerar is None:
        return []
    certificados: list[bytes] = []
    for repositorio in REPOSITORIOS_DO_WINDOWS:
        for certificado, formato, confianca in enumerar(repositorio):
            if formato == "x509_asn" and (confianca is True or SERVER_AUTH in confianca):
                certificados.append(bytes(certificado))
    return certificados


def confiar_nos_certificados_do_sistema(
    destino: Path,
    do_sistema: DoSistema = certificados_do_windows,
    base: Path | None = None,
) -> Path | None:
    """Grava em `destino` o pacote do certifi mais os certificados do sistema e aponta as
    bibliotecas para ele. Devolve o caminho, ou None (sem mexer em nada) se o sistema não
    trouxer certificados próprios. Pode ser chamada de novo: o arquivo é refeito."""
    certificados = do_sistema()
    if not certificados:
        return None
    pacote_base = (base or Path(certifi.where())).read_text(encoding="ascii")
    if not pacote_base.endswith("\n"):
        pacote_base += "\n"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        pacote_base + "".join(ssl.DER_cert_to_PEM_cert(c) for c in certificados), encoding="ascii"
    )
    httplib2.CA_CERTS = str(destino)
    # Quem já escolheu o próprio pacote para o requests continua mandando.
    if "REQUESTS_CA_BUNDLE" not in os.environ:
        os.environ["REQUESTS_CA_BUNDLE"] = str(destino)
    return destino
