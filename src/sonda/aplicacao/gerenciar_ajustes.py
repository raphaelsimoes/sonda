"""Ajustes que o usuário muda pelo app: o padrão de fábrica fica no código, a escolha dele no banco."""

from collections.abc import Collection

from sonda.aplicacao.portas import RepositorioAjustes
from sonda.dominio.cores import cor_valida
from sonda.dominio.erros import ErroSonda
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS

CHAVE_POUCOS_DADOS = "limite_poucos_dados"
CHAVE_TEMA = "tema"
CHAVE_COR_DE_DESTAQUE = "cor_de_destaque"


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


def tema_escolhido(ajustes: RepositorioAjustes, validos: Collection[str], padrao: str) -> str:
    """O tema guardado; valor estragado ou que já não existe vira o padrão."""
    guardado = ajustes.ler(CHAVE_TEMA)
    return guardado if guardado in validos else padrao


def definir_tema(ajustes: RepositorioAjustes, tema: str, validos: Collection[str]) -> None:
    if tema not in validos:
        raise ErroSonda(f"Esse tema não existe. Os disponíveis são: {', '.join(validos)}.")
    ajustes.gravar(CHAVE_TEMA, tema)


def cor_de_destaque(ajustes: RepositorioAjustes) -> str | None:
    """A cor escolhida pelo usuário (#RRGGBB); None = a do tema. Valor estragado vale como nenhum."""
    guardada = ajustes.ler(CHAVE_COR_DE_DESTAQUE)
    return guardada if cor_valida(guardada) else None


def definir_cor_de_destaque(ajustes: RepositorioAjustes, cor: str) -> None:
    if not cor_valida(cor):
        raise ErroSonda("Essa cor não serve: use o formato #RRGGBB, por exemplo #6C8CFF.")
    ajustes.gravar(CHAVE_COR_DE_DESTAQUE, cor.upper())


def restaurar_aparencia(ajustes: RepositorioAjustes) -> None:
    """Volta o tema e a cor ao padrão, sem mexer nos outros ajustes."""
    ajustes.apagar(CHAVE_TEMA)
    ajustes.apagar(CHAVE_COR_DE_DESTAQUE)
