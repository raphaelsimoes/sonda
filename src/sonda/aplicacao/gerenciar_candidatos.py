"""Casos de uso: guardar os candidatos da descoberta e registrar a decisão sobre cada um."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from sonda.aplicacao.portas import RepositorioCandidatos, RepositorioLista
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Canal
from sonda.dominio.triagem import ItemTriagem

_REAPARECEM = (Decisao.PENDENTE, Decisao.ADIADO)


class CandidatoDesconhecido(ErroSonda):
    """O canal não está entre os candidatos."""


@dataclass(frozen=True)
class ResultadoDecisao:
    candidato: Candidato
    entrou_na_lista: bool
    saiu_da_lista: bool


def registrar_triagem(
    repositorio: RepositorioCandidatos,
    lista: RepositorioLista,
    itens: Sequence[ItemTriagem],
) -> list[Candidato]:
    """Guarda os canais da triagem como candidatos e devolve os que entraram ou mudaram.

    Cada item traz os termos em que o canal apareceu. Canais da lista e candidatos já
    aprovados ou rejeitados não reaparecem. Pendentes e adiados juntam os termos novos
    e trocam o vídeo que disparou o filtro se a razão for maior.
    """
    na_lista = {canal.id for canal in lista.carregar()}
    candidatos = {candidato.canal.id: candidato for candidato in repositorio.carregar()}
    registrados: list[Candidato] = []
    for item in itens:
        canal_id = item.video.canal_id
        existente = candidatos.get(canal_id)
        if canal_id in na_lista or (existente and existente.decisao not in _REAPARECEM):
            continue
        if existente is None:
            candidato = _novo(item)
        else:
            candidato = _atualizado(existente, item)
        candidatos[canal_id] = candidato
        registrados.append(candidato)
    repositorio.salvar(list(candidatos.values()))
    return registrados


def canais_conhecidos(repositorio: RepositorioCandidatos, lista: RepositorioLista) -> set[str]:
    """Canais que não devem voltar como candidatos: os da lista e os já aprovados ou rejeitados."""
    decididos = {
        candidato.canal.id
        for candidato in repositorio.carregar()
        if candidato.decisao not in _REAPARECEM
    }
    return decididos | {canal.id for canal in lista.carregar()}


def candidatos_para_decidir(repositorio: RepositorioCandidatos) -> list[Candidato]:
    """Pendentes e adiados, da maior razão para a menor."""
    a_decidir = [c for c in repositorio.carregar() if c.decisao in _REAPARECEM]
    return sorted(a_decidir, key=lambda candidato: candidato.razao, reverse=True)


def decidir(
    repositorio: RepositorioCandidatos,
    lista: RepositorioLista,
    canal_id: str,
    decisao: Decisao,
) -> ResultadoDecisao:
    """Registra aprovar, rejeitar ou adiar, e acerta a lista de acompanhamento junto.

    - Aprovar põe o canal na lista, sem chamar a API.
    - Rejeitar descarta o canal para sempre: ele não volta como candidato.
    - Adiar deixa a decisão para depois: o canal continua na fila de candidatos.
    Rejeitar e adiar tiram da lista o canal que estiver nela (desfazem uma aprovação).
    """
    if decisao is Decisao.PENDENTE:
        raise ValueError("Decisão inválida: 'pendente' é o estado antes de decidir.")
    candidatos = repositorio.carregar()
    posicao = next((i for i, c in enumerate(candidatos) if c.canal.id == canal_id), None)
    if posicao is None:
        raise CandidatoDesconhecido(f"O canal {canal_id} não está entre os candidatos.")
    candidato = replace(candidatos[posicao], decisao=decisao)
    candidatos[posicao] = candidato
    repositorio.salvar(candidatos)
    if decisao is Decisao.APROVADO:
        return ResultadoDecisao(candidato, _incluir_na_lista(lista, candidato), False)
    return ResultadoDecisao(candidato, False, _retirar_da_lista(lista, candidato))


def _novo(item: ItemTriagem) -> Candidato:
    return Candidato(
        canal=Canal(item.video.canal_id, item.video.canal_nome),
        video_id=item.video.id,
        video_titulo=item.video.titulo,
        razao=item.razao,
        termos=tuple(dict.fromkeys(item.termos)),
    )


def _atualizado(existente: Candidato, item: ItemTriagem) -> Candidato:
    juntos = tuple(dict.fromkeys([*existente.termos, *item.termos]))
    if item.razao <= existente.razao:
        return replace(existente, termos=juntos)
    return replace(
        existente,
        termos=juntos,
        video_id=item.video.id,
        video_titulo=item.video.titulo,
        razao=item.razao,
    )


def _incluir_na_lista(lista: RepositorioLista, candidato: Candidato) -> bool:
    """Põe o canal no fim da lista; devolve False se ele já estava."""
    canais = lista.carregar()
    if any(canal.id == candidato.canal.id for canal in canais):
        return False
    lista.salvar([*canais, candidato.canal])
    return True


def _retirar_da_lista(lista: RepositorioLista, candidato: Candidato) -> bool:
    """Tira o canal da lista; devolve False se ele não estava nela."""
    canais = lista.carregar()
    restantes = [canal for canal in canais if canal.id != candidato.canal.id]
    if len(restantes) == len(canais):
        return False
    lista.salvar(restantes)
    return True
