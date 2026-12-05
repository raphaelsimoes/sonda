import ssl
from pathlib import Path

import httplib2
import pytest

from sonda.infraestrutura.youtube.certificados import (
    certificados_do_windows,
    confiar_nos_certificados_do_sistema,
)

SERVER_AUTH = "1.3.6.1.5.5.7.3.1"
BASE_PEM = (
    "-----BEGIN CERTIFICATE-----\nQkFTRQ==\n-----END CERTIFICATE-----\n"  # "BASE"
)


@pytest.fixture
def ambiente(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Isola o que a função altera (httplib2.CA_CERTS e a variável do requests) e o certifi."""
    base = tmp_path / "base.pem"
    base.write_text(BASE_PEM, encoding="ascii")
    monkeypatch.setattr(httplib2, "CA_CERTS", "original.pem")
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    return base


def _do_sistema(*certificados: bytes):  # type: ignore[no-untyped-def]
    return lambda: list(certificados)


def test_pacote_tem_o_certifi_e_os_certificados_do_sistema(ambiente: Path, tmp_path: Path) -> None:
    destino = tmp_path / "pacote.pem"

    confiar_nos_certificados_do_sistema(destino, do_sistema=_do_sistema(b"RAIZ-NORTON"), base=ambiente)

    texto = destino.read_text(encoding="ascii")
    assert texto.startswith(BASE_PEM)
    assert ssl.DER_cert_to_PEM_cert(b"RAIZ-NORTON") in texto


def test_aponta_httplib2_e_requests_para_o_pacote(
    ambiente: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destino = tmp_path / "pacote.pem"

    devolvido = confiar_nos_certificados_do_sistema(
        destino, do_sistema=_do_sistema(b"X"), base=ambiente
    )

    assert devolvido == destino
    assert httplib2.CA_CERTS == str(destino)
    import os

    assert os.environ["REQUESTS_CA_BUNDLE"] == str(destino)


def test_respeita_o_pacote_que_o_usuario_ja_configurou_para_o_requests(
    ambiente: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "meu_pacote.pem")

    confiar_nos_certificados_do_sistema(
        tmp_path / "pacote.pem", do_sistema=_do_sistema(b"X"), base=ambiente
    )

    import os

    assert os.environ["REQUESTS_CA_BUNDLE"] == "meu_pacote.pem"


def test_sem_certificados_do_sistema_nao_mexe_em_nada(ambiente: Path, tmp_path: Path) -> None:
    destino = tmp_path / "pacote.pem"

    devolvido = confiar_nos_certificados_do_sistema(destino, do_sistema=_do_sistema(), base=ambiente)

    assert devolvido is None
    assert not destino.exists()
    assert httplib2.CA_CERTS == "original.pem"


def test_chamar_de_novo_nao_duplica_certificados(ambiente: Path, tmp_path: Path) -> None:
    destino = tmp_path / "pacote.pem"
    for _ in range(2):
        confiar_nos_certificados_do_sistema(destino, do_sistema=_do_sistema(b"X"), base=ambiente)

    assert destino.read_text(encoding="ascii").count("BEGIN CERTIFICATE") == 2  # base + 1


def test_cria_a_pasta_do_pacote_se_faltar(ambiente: Path, tmp_path: Path) -> None:
    destino = tmp_path / "dados" / "pacote.pem"

    confiar_nos_certificados_do_sistema(destino, do_sistema=_do_sistema(b"X"), base=ambiente)

    assert destino.exists()


# --- certificados_do_windows ----------------------------------------------


def _loja(**por_nome: list[tuple[bytes, str, object]]):  # type: ignore[no-untyped-def]
    return lambda nome: por_nome.get(nome, [])


def test_inclui_certificado_de_confianca_total_ou_para_servidores() -> None:
    enumerar = _loja(
        ROOT=[
            (b"total", "x509_asn", True),
            (b"servidor", "x509_asn", {SERVER_AUTH}),
        ],
        CA=[(b"intermediario", "x509_asn", True)],
    )

    assert certificados_do_windows(enumerar) == [b"total", b"servidor", b"intermediario"]


def test_ignora_certificado_sem_confianca_para_servidores_ou_em_outro_formato() -> None:
    enumerar = _loja(
        ROOT=[
            (b"so-email", "x509_asn", {"1.3.6.1.5.5.7.3.4"}),
            (b"pkcs", "pkcs_7_asn", True),
        ]
    )

    assert certificados_do_windows(enumerar) == []


def test_fora_do_windows_nao_ha_repositorio_e_devolve_lista_vazia() -> None:
    assert certificados_do_windows(None) == []
