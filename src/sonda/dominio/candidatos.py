"""Candidato a entrar na lista de acompanhamento e a decisão sobre ele."""

from dataclasses import dataclass
from enum import StrEnum

from sonda.dominio.modelos import Canal


class Decisao(StrEnum):
    PENDENTE = "pendente"
    APROVADO = "aprovado"
    REJEITADO = "rejeitado"
    ADIADO = "adiado"


@dataclass(frozen=True)
class Candidato:
    """Canal achado na descoberta, com o vídeo que disparou o filtro e os termos que o trouxeram."""

    canal: Canal
    video_id: str
    video_titulo: str
    razao: float
    termos: tuple[str, ...]
    decisao: Decisao = Decisao.PENDENTE
