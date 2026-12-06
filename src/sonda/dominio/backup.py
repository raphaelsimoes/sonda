"""O que se sabe de um backup do banco: onde está, quando foi feito e quanto pesa."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class InfoDoBackup:
    caminho: Path
    feito_em: datetime
    tamanho: int  # em bytes
