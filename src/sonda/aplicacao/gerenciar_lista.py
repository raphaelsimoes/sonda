"""Casos de uso da lista de acompanhamento: listar, adicionar e remover canais."""

from sonda.aplicacao.portas import FonteCanais, RepositorioLista
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Canal


class CanalJaNaLista(ErroSonda):
    """O canal já está na lista de acompanhamento."""


class CanalForaDaLista(ErroSonda):
    """O canal não está na lista de acompanhamento."""


def listar_canais(repositorio: RepositorioLista) -> list[Canal]:
    return repositorio.carregar()


def adicionar_canal(repositorio: RepositorioLista, fonte: FonteCanais, canal_id: str) -> Canal:
    """Valida o canal na fonte (gasta cota) e o guarda no fim da lista."""
    canais = repositorio.carregar()
    if any(canal.id == canal_id for canal in canais):
        raise CanalJaNaLista(f"O canal {canal_id} já está na lista.")
    novo = fonte.canal(canal_id)
    repositorio.salvar([*canais, novo])
    return novo


def remover_canal(repositorio: RepositorioLista, canal_id: str) -> Canal:
    canais = repositorio.carregar()
    removido = next((canal for canal in canais if canal.id == canal_id), None)
    if removido is None:
        raise CanalForaDaLista(f"O canal {canal_id} não está na lista.")
    repositorio.salvar([canal for canal in canais if canal.id != canal_id])
    return removido
