"""Quando o login foi feito e se ele está perto de vencer (estimativa; ver dominio.validade_do_login)."""

from datetime import datetime

from sonda.aplicacao.portas import RepositorioAjustes
from sonda.dominio.validade_do_login import StatusDoLogin, situacao_do_login

CHAVE_LOGIN_FEITO_EM = "login_feito_em"


def registrar_login(ajustes: RepositorioAjustes, agora: datetime) -> None:
    """Chamado a cada login bem-sucedido: grava o momento (com fuso) nos ajustes."""
    ajustes.gravar(CHAVE_LOGIN_FEITO_EM, agora.isoformat())


def consultar_status_do_login(
    ajustes: RepositorioAjustes, data_do_arquivo_do_token: datetime | None, agora: datetime
) -> StatusDoLogin:
    """O registro nos ajustes vale mais; sem ele (login antigo), a data de modificação do token; sem as duas, desconhecido."""
    return situacao_do_login(_registrado(ajustes) or data_do_arquivo_do_token, agora)


def _registrado(ajustes: RepositorioAjustes) -> datetime | None:
    guardado = ajustes.ler(CHAVE_LOGIN_FEITO_EM)
    if guardado is None:
        return None
    try:
        momento = datetime.fromisoformat(guardado)
    except ValueError:
        return None
    return momento.astimezone() if momento.tzinfo is None else momento
