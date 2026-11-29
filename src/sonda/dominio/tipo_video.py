"""Classificação de vídeo longo ou Short a partir da duração e da data.

A Data API não informa o tipo nem a proporção da tela, então o resultado é um
"provável Short": um vídeo horizontal curto pode ser marcado como Short.
Para o meu canal, preferir o tipo oficial da Analytics API (creatorContentType).
Regra oficial: https://support.google.com/youtube/answer/15424877
"""

from datetime import UTC, datetime, timedelta
from enum import StrEnum

INICIO_SHORTS_DE_3_MIN = datetime(2024, 10, 15, tzinfo=UTC)
LIMITE_SHORT_ANTIGO = timedelta(seconds=60)
LIMITE_SHORT_ATUAL = timedelta(minutes=3)


class TipoVideo(StrEnum):
    LONGO = "longo"
    SHORT = "short"


def classificar_tipo(duracao: timedelta, publicado_em: datetime) -> TipoVideo:
    limite = (
        LIMITE_SHORT_ATUAL if publicado_em >= INICIO_SHORTS_DE_3_MIN else LIMITE_SHORT_ANTIGO
    )
    return TipoVideo.SHORT if duracao <= limite else TipoVideo.LONGO
