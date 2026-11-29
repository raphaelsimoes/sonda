"""Palavras-chave da descoberta, por idioma."""

from dataclasses import dataclass
from enum import StrEnum


class Idioma(StrEnum):
    PT = "pt"
    EN = "en"


@dataclass(frozen=True)
class Palavra:
    termo: str
    idioma: Idioma
