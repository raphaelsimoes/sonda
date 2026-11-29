"""Casos de uso: guardar os candidatos da descoberta e registrar a decisão sobre cada um."""

from collections.abc import Sequence
from dataclasses import replace

from sonda.aplicacao.portas import RepositorioCandidatos, RepositorioLista
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Canal
from sonda.dominio.triagem import ItemTriagem

_REAPARECEM = (Decisao.PENDENTE, Decisao.ADIADO)


class CandidatoDesconhecido(ErroSonda):
    """O canal não está entre os candidatos."""


def registrar_triagem(
    repositorio: RepositorioCandidatos,
    lista: RepositorioLista,
    itens: Sequence[ItemTriagem],
    termos: Sequence[str],
) -> list[Candidato]:
    """Guarda os canais da triagem como candidatos e devolve os que entraram ou mudaram.

    Canais da lista e candidatos já aprovados ou rejeitados não reaparecem. Pendentes e
    adiados juntam os termos novos e trocam o vídeo que disparou o filtro se a razão for maior.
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
            candidato = _novo(item, termos)
        else:
            candidato = _atualizado(existente, item, termos)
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
) -> Candidato:
    """Registra aprovar, rejeitar ou adiar. Aprovar põe o canal na lista, sem chamar a API."""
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
        _incluir_na_lista(lista, candidato)
    return candidato


def _novo(item: ItemTriagem, termos: Sequence[str]) -> Candidato:
    return Candidato(
        canal=Canal(item.video.canal_id, item.video.canal_nome),
        video_id=item.video.id,
        video_titulo=item.video.titulo,
        razao=item.razao,
        termos=tuple(dict.fromkeys(termos)),
    )


def _atualizado(existente: Candidato, item: ItemTriagem, termos: Sequence[str]) -> Candidato:
    juntos = tuple(dict.fromkeys([*existente.termos, *termos]))
    if item.razao <= existente.razao:
        return replace(existente, termos=juntos)
    return replace(
        existente,
        termos=juntos,
        video_id=item.video.id,
        video_titulo=item.video.titulo,
        razao=item.razao,
    )


def _incluir_na_lista(lista: RepositorioLista, candidato: Candidato) -> None:
    canais = lista.carregar()
    if all(canal.id != candidato.canal.id for canal in canais):
        lista.salvar([*canais, candidato.canal])
