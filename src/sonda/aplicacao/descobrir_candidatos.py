"""Caso de uso: descobrir canais candidatos (busca por palavras, triagem e memória)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sonda.aplicacao.gerenciar_candidatos import canais_conhecidos, registrar_triagem
from sonda.aplicacao.portas import (
    FonteBusca,
    FonteCandidatos,
    RepositorioCandidatos,
    RepositorioLista,
)
from sonda.aplicacao.triar_candidatos import triar_candidatos
from sonda.aplicacao.varrer_termos import varrer_termos
from sonda.dominio.candidatos import Candidato
from sonda.dominio.janelas import Janela
from sonda.dominio.modelos import Canal
from sonda.dominio.palavras import Palavra


@dataclass(frozen=True)
class ResultadoDescoberta:
    buscas_feitas: int
    registrados: list[Candidato]
    sem_inscritos: list[Canal]


def descobrir_candidatos(
    *,
    fonte_busca: FonteBusca,
    fonte_candidatos: FonteCandidatos,
    candidatos: RepositorioCandidatos,
    lista: RepositorioLista,
    palavras: Sequence[Palavra],
    janelas: Sequence[Janela],
    buscas_disponiveis: int | None,
    idade_minima_dias: int,
    agora: datetime,
    minimo_termos: int = 1,
) -> ResultadoDescoberta:
    """Varre as palavras nas janelas, tria pela razão views ÷ inscritos e guarda os canais.

    Recusa antes da primeira busca se a conta passar do saldo. Canais da lista e já
    aprovados ou rejeitados não voltam e não gastam cota com inscritos.
    """
    varredura = varrer_termos(fonte_busca, palavras, janelas, buscas_disponiveis)
    triagem = triar_candidatos(
        fonte_candidatos,
        varredura.video_ids,
        idade_minima_dias,
        agora,
        canais_ignorados=canais_conhecidos(candidatos, lista),
        termos_por_canal=varredura.termos_por_canal,
        minimo_termos=minimo_termos,
    )
    registrados = registrar_triagem(candidatos, lista, [*triagem.longos, *triagem.shorts])
    return ResultadoDescoberta(varredura.buscas_feitas, registrados, triagem.sem_inscritos)
