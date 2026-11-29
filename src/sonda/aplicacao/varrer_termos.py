"""Caso de uso: buscar todas as palavras-chave e contar em quantos termos cada canal apareceu."""

from collections.abc import Sequence
from dataclasses import dataclass

from sonda.aplicacao.portas import FonteBusca
from sonda.dominio.aparicoes import contar_aparicoes
from sonda.dominio.palavras import Palavra


@dataclass(frozen=True)
class Varredura:
    video_ids: list[str]
    termos_por_canal: dict[str, tuple[str, ...]]


def varrer_termos(fonte: FonteBusca, palavras: Sequence[Palavra]) -> Varredura:
    """Faz uma busca por palavra (com o idioma dela) e junta os vídeos e os canais achados."""
    achados_por_termo = [
        (palavra.termo, fonte.buscar(palavra.termo, palavra.idioma)) for palavra in palavras
    ]
    video_ids = dict.fromkeys(
        achado.video_id for _, achados in achados_por_termo for achado in achados
    )
    return Varredura(list(video_ids), contar_aparicoes(achados_por_termo))
