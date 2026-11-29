"""Casos de uso: as palavras-chave da descoberta (listar, adicionar, remover)."""

from sonda.aplicacao.portas import RepositorioPalavras
from sonda.dominio.erros import ErroSonda
from sonda.dominio.palavras import Idioma, Palavra


class TermoInvalido(ErroSonda):
    """O termo não serve como palavra-chave."""


class PalavraJaExiste(ErroSonda):
    """A palavra já está cadastrada nesse idioma."""


class PalavraForaDaLista(ErroSonda):
    """A palavra não está cadastrada nesse idioma."""


def listar_palavras(
    repositorio: RepositorioPalavras, idioma: Idioma | None = None
) -> list[Palavra]:
    palavras = repositorio.carregar()
    if idioma is None:
        return palavras
    return [palavra for palavra in palavras if palavra.idioma is idioma]


def adicionar_palavra(repositorio: RepositorioPalavras, termo: str, idioma: Idioma) -> Palavra:
    limpo = _limpar(termo)
    if not limpo:
        raise TermoInvalido("O termo não pode ficar vazio.")
    palavras = repositorio.carregar()
    if _posicao(palavras, limpo, idioma) is not None:
        raise PalavraJaExiste(f"A palavra '{limpo}' já está cadastrada em {idioma}.")
    palavra = Palavra(limpo, idioma)
    repositorio.salvar([*palavras, palavra])
    return palavra


def remover_palavra(repositorio: RepositorioPalavras, termo: str, idioma: Idioma) -> Palavra:
    limpo = _limpar(termo)
    palavras = repositorio.carregar()
    posicao = _posicao(palavras, limpo, idioma)
    if posicao is None:
        raise PalavraForaDaLista(f"A palavra '{limpo}' não está cadastrada em {idioma}.")
    removida = palavras.pop(posicao)
    repositorio.salvar(palavras)
    return removida


def _limpar(termo: str) -> str:
    return " ".join(termo.split())


def _posicao(palavras: list[Palavra], termo: str, idioma: Idioma) -> int | None:
    procurado = termo.casefold()
    for posicao, palavra in enumerate(palavras):
        if palavra.idioma is idioma and palavra.termo.casefold() == procurado:
            return posicao
    return None
