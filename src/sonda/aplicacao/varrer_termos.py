"""Caso de uso: buscar todas as palavras-chave e contar em quantos termos cada canal apareceu."""

from collections.abc import Sequence
from dataclasses import dataclass

from sonda.aplicacao.planejar_busca import CotaDeBuscaInsuficiente, planejar_busca
from sonda.aplicacao.portas import FonteBusca
from sonda.dominio.aparicoes import Achado, contar_aparicoes
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Palavra


@dataclass(frozen=True)
class Varredura:
    video_ids: list[str]
    termos_por_canal: dict[str, tuple[str, ...]]
    buscas_feitas: int


def varrer_termos(
    fonte: FonteBusca,
    palavras: Sequence[Palavra],
    janelas: Sequence[Janela] = (),
    buscas_disponiveis: int | None = None,
) -> Varredura:
    """Busca cada palavra (com o idioma dela) em cada janela e junta vídeos e canais.

    Se a conta passar do saldo de buscas, recusa antes da primeira busca (tudo ou nada).
    """
    plano = planejar_busca(palavras, janelas, buscas_disponiveis)
    if not plano.cabe:
        raise CotaDeBuscaInsuficiente(
            f"A varredura gastaria {plano.buscas} buscas e só restam {plano.disponiveis} "
            "hoje. Reduza o período, aumente o tamanho da janela ou use menos palavras."
        )
    achados_por_termo: list[tuple[str, list[Achado]]] = [
        (palavra.termo, fonte.buscar(palavra.termo, palavra.idioma, janela))
        for palavra in palavras
        for janela in (janelas or [None])
    ]
    video_ids = dict.fromkeys(
        achado.video_id for _, achados in achados_por_termo for achado in achados
    )
    return Varredura(list(video_ids), contar_aparicoes(achados_por_termo), plano.buscas)
