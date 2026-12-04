import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials

from sonda.infraestrutura.youtube.login import (
    ESCOPO,
    ClienteAusente,
    LoginAusente,
    LoginIncompleto,
    LoginVencido,
    fazer_login,
    localizar_cliente,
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


# --- localizar_cliente e fazer_login --------------------------------------


def test_cliente_ausente_explica_onde_colocar_o_json(tmp_path: Path) -> None:
    with pytest.raises(ClienteAusente, match="client_secret"):
        localizar_cliente(tmp_path)


def test_cliente_unico_e_localizado_pelo_nome_do_google(tmp_path: Path) -> None:
    arquivo = tmp_path / "client_secret_123.apps.googleusercontent.com.json"
    arquivo.write_text("{}", encoding="utf-8")
    assert localizar_cliente(tmp_path) == arquivo


def test_dois_clientes_e_ambiguo(tmp_path: Path) -> None:
    for nome in ("client_secret_1.json", "client_secret_2.json"):
        (tmp_path / nome).write_text("{}", encoding="utf-8")
    with pytest.raises(ClienteAusente, match="mais de um"):
        localizar_cliente(tmp_path)


def _credenciais_novas(*, refresh_token: str | None = "token-de-renovacao") -> Credentials:
    return Credentials(
        token="token-de-acesso",
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id="client-id",
        client_secret="client-secret",
        scopes=[ESCOPO],
        expiry=(datetime.now(UTC) + timedelta(hours=1)).replace(tzinfo=None),
    )


def test_fazer_login_grava_o_token_que_o_obter_credenciais_le(tmp_path: Path) -> None:
    cliente = tmp_path / "client_secret.json"
    token = tmp_path / "pasta_nova" / "token.json"

    fazer_login(cliente, token, fluxo=lambda caminho: _credenciais_novas())

    assert obter_credenciais(token, renovar=_nao_deve_renovar).token == "token-de-acesso"


def test_fazer_login_entrega_ao_fluxo_o_arquivo_do_cliente(tmp_path: Path) -> None:
    cliente = tmp_path / "client_secret.json"
    recebidos: list[Path] = []

    def fluxo(caminho: Path) -> Credentials:
        recebidos.append(caminho)
        return _credenciais_novas()

    fazer_login(cliente, tmp_path / "token.json", fluxo=fluxo)

    assert recebidos == [cliente]


def test_login_sem_token_de_renovacao_nao_e_gravado(tmp_path: Path) -> None:
    token = tmp_path / "token.json"
    with pytest.raises(LoginIncompleto, match="configurar login"):
        fazer_login(
            tmp_path / "client_secret.json",
            token,
            fluxo=lambda caminho: _credenciais_novas(refresh_token=None),
        )
    assert not token.exists()
