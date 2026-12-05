"""Desempenho de um vídeo num período, como a Analytics API entrega."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DesempenhoVideo:
    video_id: str
    views: int
    minutos_assistidos: int
    duracao_media: float  # segundos
    percentual_medio: float  # escala a conferir na primeira rodada real (0 a 100 ou 0 a 1)
    inscritos_ganhos: int
