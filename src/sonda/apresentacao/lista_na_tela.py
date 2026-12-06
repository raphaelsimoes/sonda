"""Adicionar e remover canais da lista pela janela: sem NiceGUI, para ser testado sem janela.

Mesma regra da CLI (`lista adicionar` e `lista remover`): cada ID é tratado por conta própria e
um que falha por motivo do próprio canal não impede os outros; um erro geral (como a cota
acabar) interrompe tudo, porque os próximos falhariam do mesmo jeito.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from sonda.aplicacao.gerenciar_lista import CanalForaDaLista, CanalJaNaLista, adicionar_canal, remover_canal
from sonda.aplicacao.portas import FonteCanais, RepositorioLista
from sonda.dominio.erros import CanalNaoEncontrado, ErroSonda
from sonda.dominio.modelos import Canal

TEXTO_DO_CUSTO_DE_ADICIONAR = (
    "Adicionar confere cada canal na Data API: 1 unidade por canal. Canal que já está na lista não gasta."
)


@dataclass(frozen=True)
class ResultadoDaLista:
    canais: list[Canal] = field(default_factory=list)
    falhas: list[str] = field(default_factory=list)


def separar_ids(texto: str) -> list[str]:
    """IDs separados por espaço, vírgula, ponto e vírgula ou linha; sem repetição, na ordem."""
    return list(dict.fromkeys(parte for parte in re.split(r"[\s,;]+", texto) if parte))


def adicionar_varios(ids: list[str], repositorio: RepositorioLista, fonte: FonteCanais) -> ResultadoDaLista:
    return _para_cada(ids, lambda canal_id: adicionar_canal(repositorio, fonte, canal_id), (CanalJaNaLista, CanalNaoEncontrado))


def remover_varios(ids: list[str], repositorio: RepositorioLista) -> ResultadoDaLista:
    return _para_cada(ids, lambda canal_id: remover_canal(repositorio, canal_id), (CanalForaDaLista,))


def linhas_do_resultado(resultado: ResultadoDaLista, rotulo: str, nenhum: str) -> list[str]:
    feitos = [f"{rotulo}: {canal.nome} ({canal.id})" for canal in resultado.canais]
    return [*(feitos or [nenhum]), *resultado.falhas]


def _para_cada(
    ids: list[str], operacao: Callable[[str], Canal], erros_por_canal: tuple[type[ErroSonda], ...]
) -> ResultadoDaLista:
    canais: list[Canal] = []
    falhas: list[str] = []
    for canal_id in dict.fromkeys(ids):
        try:
            canais.append(operacao(canal_id))
        except erros_por_canal as erro:
            falhas.append(str(erro))
    return ResultadoDaLista(canais, falhas)
