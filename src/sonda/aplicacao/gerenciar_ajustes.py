"""Ajustes que o usuário muda pelo app: o padrão de fábrica fica no código, a escolha dele no banco."""

from sonda.aplicacao.portas import RepositorioAjustes
from sonda.dominio.erros import ErroSonda
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS

CHAVE_POUCOS_DADOS = "limite_poucos_dados"


def limite_poucos_dados(ajustes: RepositorioAjustes) -> int:
    """Impressões abaixo das quais o CTR "ainda diz pouco"; valor estragado vira o padrão."""
    guardado = ajustes.ler(CHAVE_POUCOS_DADOS)
    if guardado is None:
        return LIMITE_POUCOS_DADOS
    try:
        limite = int(guardado)
    except ValueError:
        return LIMITE_POUCOS_DADOS
    return limite if limite >= 1 else LIMITE_POUCOS_DADOS


def definir_limite_poucos_dados(ajustes: RepositorioAjustes, limite: int) -> None:
    if limite < 1:
        raise ErroSonda("O limite de poucos dados precisa ser pelo menos 1 impressão.")
    ajustes.gravar(CHAVE_POUCOS_DADOS, str(limite))


def restaurar_limite_poucos_dados(ajustes: RepositorioAjustes) -> None:
    ajustes.apagar(CHAVE_POUCOS_DADOS)
