"""Modelos do domínio: os dados que circulam entre as camadas."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Video:
    id: str
    canal_id: str
    views: int
    publicado_em: datetime
