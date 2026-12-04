import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials

from sonda.infraestrutura.youtube.login import (
    ESCOPO,
    LoginAusente,
    LoginVencido,
    obter_credenciais,
)


def _gravar_token(caminho: Path, *, validade: timedelta) -> None:
    expiracao = datetime.now(UTC) + validade
    credenciais = Credentials(
        token="token-de-acesso",
        refresh_token="token-de-renovacao",
        token_uri="https://oauth2.googleapis.com/token",
        client_id="client-id",
        client_secret="client-secret",
        scopes=[ESCOPO],
        expiry=expiracao.replace(tzinfo=None),
    )
    caminho.write_text(credenciais.to_json(), encoding="utf-8")


def _nao_deve_renovar(_: Credentials) -> None:
    raise AssertionError("não devia renovar um token ainda válido")


def test_sem_token_pede_o_login_e_diz_qual_comando(tmp_path: Path) -> None:
    with pytest.raises(LoginAusente, match="configurar login"):
        obter_credenciais(tmp_path / "token.json", renovar=_nao_deve_renovar)


def test_token_valido_e_devolvido_sem_renovar(tmp_path: Path) -> None:
    caminho = tmp_path / "token.json"
    _gravar_token(caminho, validade=timedelta(hours=1))
    credenciais = obter_credenciais(caminho, renovar=_nao_deve_renovar)
    assert credenciais.token == "token-de-acesso"


def test_token_expirado_e_renovado_e_regravado(tmp_path: Path) -> None:
    caminho = tmp_path / "token.json"
    _gravar_token(caminho, validade=timedelta(minutes=-5))

    def renovar(credenciais: Credentials) -> None:
        credenciais.token = "token-novo"
        credenciais.expiry = (datetime.now(UTC) + timedelta(hours=1)).replace(tzinfo=None)

    credenciais = obter_credenciais(caminho, renovar=renovar)

    assert credenciais.token == "token-novo"
    assert json.loads(caminho.read_text(encoding="utf-8"))["token"] == "token-novo"


def test_login_vencido_explica_que_e_normal_e_como_refazer(tmp_path: Path) -> None:
    caminho = tmp_path / "token.json"
    _gravar_token(caminho, validade=timedelta(minutes=-5))

    def renovar(_: Credentials) -> None:
        raise RefreshError("invalid_grant: Token has been expired or revoked.")

    with pytest.raises(LoginVencido) as erro:
        obter_credenciais(caminho, renovar=renovar)

    mensagem = str(erro.value)
    assert "7 dias" in mensagem
    assert "configurar login" in mensagem


def test_outro_erro_de_renovacao_nao_e_chamado_de_login_vencido(tmp_path: Path) -> None:
    caminho = tmp_path / "token.json"
    _gravar_token(caminho, validade=timedelta(minutes=-5))

    def renovar(_: Credentials) -> None:
        raise RefreshError("invalid_client: The OAuth client was not found.")

    with pytest.raises(RefreshError):
        obter_credenciais(caminho, renovar=renovar)
