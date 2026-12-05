"""Curva de retenção de um vídeo, como a Analytics API entrega."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PontoDeRetencao:
    razao_do_video: float  # elapsedVideoTimeRatio: 0 a 1 do tempo do vídeo
    audiencia: float  # audienceWatchRatio: pode passar de 1 se trechos forem reassistidos
    desempenho_relativo: float | None  # relativeRetentionPerformance: 0 a 1, 0,5 = mediana


@dataclass(frozen=True)
class CurvaDeRetencao:
    video_id: str
    pontos: list[PontoDeRetencao]


def audiencia_em(curva: CurvaDeRetencao, razao: float) -> float:
    """Audiência num ponto do vídeo (0 a 1 do tempo), interpolando entre os pontos vizinhos."""
    pontos = sorted(curva.pontos, key=lambda p: p.razao_do_video)
    if not pontos:
        raise ValueError("A curva de retenção não tem nenhum ponto.")
    if razao <= pontos[0].razao_do_video:
        return pontos[0].audiencia
    for anterior, seguinte in zip(pontos, pontos[1:]):
        if razao <= seguinte.razao_do_video:
            largura = seguinte.razao_do_video - anterior.razao_do_video
            fracao = (razao - anterior.razao_do_video) / largura
            return anterior.audiencia + fracao * (seguinte.audiencia - anterior.audiencia)
    return pontos[-1].audiencia


def maior_queda(curva: CurvaDeRetencao) -> tuple[float, float, float] | None:
    """(início, fim, quanto caiu) do trecho entre dois pontos seguidos em que o público mais saiu."""
    pontos = sorted(curva.pontos, key=lambda p: p.razao_do_video)
    melhor: tuple[float, float, float] | None = None
    for anterior, seguinte in zip(pontos, pontos[1:]):
        queda = anterior.audiencia - seguinte.audiencia
        if queda > 0 and (melhor is None or queda > melhor[2]):
            melhor = (anterior.razao_do_video, seguinte.razao_do_video, queda)
    return melhor
