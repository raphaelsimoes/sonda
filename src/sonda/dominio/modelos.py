"""Modelos do domínio: os dados que circulam entre as camadas."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sonda.dominio.tipo_video import TipoVideo


@dataclass(frozen=True)
class Video:
    id: str
    canal_id: str
    views: int
    publicado_em: datetime
    tipo: TipoVideo
    titulo: str
    canal_nome: str
    duracao: timedelta | None = None


@dataclass(frozen=True)
class Outlier:
    video: Video
    razao: float


@dataclass(frozen=True)
class Canal:
    id: str
    nome: str
