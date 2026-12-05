"""Alcance de um vídeo em um dia: impressões da miniatura e CTR (Reporting API)."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class AlcanceDiario:
    dia: date
    video_id: str
    impressoes: int
    # Exatamente como o YouTube entrega. A escala (0 a 1 ou porcentagem) ainda será confirmada
    # com um dia que tenha cliques; por isso nada aqui converte ou interpreta.
    ctr: float
