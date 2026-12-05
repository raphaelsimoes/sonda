"""Curva de retenção de um vídeo, como a Analytics API entrega."""

from dataclasses import dataclass

from sonda.dominio.formatacao import duracao_mmss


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


def momentos_da_curva(duracao: float | None) -> list[tuple[str, float]]:
    """(rótulo, posição de 0 a 1) dos momentos-chave: 0:15, 0:30, 1:00 e 1:30 (só os que cabem
    no vídeo), meio e fim; sem a duração, posições em porcentagem do vídeo."""
    if duracao is None:
        return [(f"{p}% do vídeo", p / 100) for p in (5, 10, 25, 50, 75, 100)]
    segundos = [(duracao_mmss(s), s / duracao) for s in (15, 30, 60, 90) if s < duracao]
    return [
        *segundos,
        (f"Meio ({duracao_mmss(duracao / 2)})", 0.5),
        (f"Fim ({duracao_mmss(duracao)})", 1.0),
    ]


def momento_do_video(razao: float, duracao: float | None) -> str:
    return f"{razao * 100:.0f}% do vídeo" if duracao is None else duracao_mmss(razao * duracao)
