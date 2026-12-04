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
from google_auth_oauthlib.flow import InstalledAppFlow

from sonda.dominio.erros import ErroSonda

ESCOPO = "https://www.googleapis.com/auth/yt-analytics.readonly"

Renovador = Callable[[Credentials], None]
FluxoDeLogin = Callable[[Path], Credentials]
COMANDO_LOGIN = "poetry run python -m sonda configurar login"


class LoginAusente(ErroSonda):
    """O login do canal ainda não foi feito."""


class ClienteAusente(ErroSonda):
    """O JSON do client OAuth (baixado do Google Cloud) não está em config/segredos."""


class LoginIncompleto(ErroSonda):
    """O Google não entregou o token de renovação, então o login não duraria."""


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
            f"Ainda não há login do canal. Rode: {COMANDO_LOGIN}"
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
            f"Para refazer, rode: {COMANDO_LOGIN}"
        ) from None


def localizar_cliente(pasta_segredos: Path) -> Path:
    """Acha o JSON do client OAuth pelo nome que o Google dá ao baixar (client_secret*.json)."""
    encontrados = sorted(pasta_segredos.glob("client_secret*.json"))
    if not encontrados:
        raise ClienteAusente(
            "Não achei o arquivo do client OAuth. Baixe o JSON no Google Cloud (Credenciais) "
            f"e salve em: {pasta_segredos} (o nome começa com client_secret)."
        )
    if len(encontrados) > 1:
        raise ClienteAusente(
            f"Há mais de um arquivo client_secret*.json em {pasta_segredos}. "
            "Deixe só o do client que você quer usar."
        )
    return encontrados[0]


def _fluxo_no_navegador(caminho_cliente: Path) -> Credentials:
    fluxo = InstalledAppFlow.from_client_secrets_file(str(caminho_cliente), [ESCOPO])
    # prompt=consent garante que o Google entregue o token de renovação.
    return fluxo.run_local_server(port=0, prompt="consent")


def fazer_login(
    caminho_cliente: Path, caminho_token: Path, fluxo: FluxoDeLogin = _fluxo_no_navegador
) -> None:
    """Faz o login no navegador e grava o token. Só grava se vier o token de renovação."""
    credenciais = fluxo(caminho_cliente)
    if not credenciais.refresh_token:
        raise LoginIncompleto(
            "O Google não entregou o token de renovação. Tente de novo: " + COMANDO_LOGIN
        )
    caminho_token.parent.mkdir(parents=True, exist_ok=True)
    caminho_token.write_text(credenciais.to_json(), encoding="utf-8")
