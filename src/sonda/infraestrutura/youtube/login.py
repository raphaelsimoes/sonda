"""Login OAuth do canal: guarda o token, renova e detecta o login vencido.

O app OAuth fica em modo de teste, então o Google derruba o login a cada 7 dias
(`invalid_grant`). Isso é esperado: a mensagem diz como refazer, sem traceback.
Nunca imprimir o conteúdo do token.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from sonda.dominio.erros import ErroSonda

ESCOPO = "https://www.googleapis.com/auth/yt-analytics.readonly"

Renovador = Callable[[Credentials], None]


class LoginAusente(ErroSonda):
    """O login do canal ainda não foi feito."""


class LoginVencido(ErroSonda):
    """O Google derrubou o login (normal no modo de teste: vale por 7 dias)."""


def _renovar_pela_rede(credenciais: Credentials) -> None:
    credenciais.refresh(Request())


def obter_credenciais(caminho_token: Path, renovar: Renovador = _renovar_pela_rede) -> Credentials:
    """Devolve credenciais prontas para uso, renovando e regravando o token se preciso."""
    try:
        credenciais = Credentials.from_authorized_user_file(str(caminho_token), [ESCOPO])
    except FileNotFoundError:
        raise LoginAusente(
            "Ainda não há login do canal. Rode: poetry run python -m sonda configurar login"
        ) from None
    if _vencido(credenciais):
        _renovar(credenciais, renovar)
        caminho_token.write_text(credenciais.to_json(), encoding="utf-8")
    return credenciais


def _vencido(credenciais: Credentials) -> bool:
    expiracao = credenciais.expiry
    return expiracao is None or expiracao.replace(tzinfo=UTC) <= datetime.now(UTC)


def _renovar(credenciais: Credentials, renovar: Renovador) -> None:
    try:
        renovar(credenciais)
    except RefreshError as erro:
        if "invalid_grant" not in str(erro):
            raise
        raise LoginVencido(
            "O login do canal venceu. Isso é normal: no modo de teste do Google ele dura 7 dias. "
            "Para refazer, rode: poetry run python -m sonda configurar login"
        ) from None
