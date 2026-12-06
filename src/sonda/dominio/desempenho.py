"""Desempenho de um vídeo num período, como a Analytics API entrega."""

from dataclasses import dataclass

# Valores de `creatorContentType` (Analytics API) e o nome em português de cada um.
_ROTULOS_DO_TIPO = {
    "VIDEO_ON_DEMAND": "Longo",
    "SHORTS": "Short",
    "LIVE_STREAM": "Ao vivo",
    "STORY": "Story",
}


@dataclass(frozen=True)
class DesempenhoVideo:
    video_id: str
    views: int
    minutos_assistidos: int
    duracao_media: float  # segundos
    percentual_medio: float  # escala de 0 a 100 (conferido em 05/12/2026)
    inscritos_ganhos: int
    tipo: str | None = None  # `creatorContentType`; None: baixado antes de a Sonda guardar o tipo


def rotulo_do_tipo(tipo: str | None) -> str:
    """Nome em português do tipo; "-" se desconhecido; o código original se o YouTube criar um novo."""
    if tipo is None:
        return "-"
    return _ROTULOS_DO_TIPO.get(tipo, tipo)
