"""Cores: validação de hexadecimal e escolha do texto (claro ou escuro) pelo contraste."""

import re

_HEXADECIMAL = re.compile(r"#[0-9A-Fa-f]{6}")
TEXTO_ESCURO = "#10131A"
TEXTO_CLARO = "#FFFFFF"
_LIMITE_DE_LUMINANCIA = 0.4  # acima disso o fundo é claro e o texto precisa ser escuro


def cor_valida(cor: object) -> bool:
    """Só `#RRGGBB`; sem `#`, com 3 dígitos, com transparência ou com nome não valem."""
    return isinstance(cor, str) and _HEXADECIMAL.fullmatch(cor) is not None


def texto_sobre(cor: str) -> str:
    """Texto escuro sobre cor clara e claro sobre cor escura (luminância relativa, como no WCAG)."""
    numero = int(cor[1:], 16)
    luminancia = (
        0.2126 * _canal(numero >> 16)
        + 0.7152 * _canal((numero >> 8) & 255)
        + 0.0722 * _canal(numero & 255)
    )
    return TEXTO_ESCURO if luminancia > _LIMITE_DE_LUMINANCIA else TEXTO_CLARO


def _canal(valor: int) -> float:
    proporcao = valor / 255
    return proporcao / 12.92 if proporcao <= 0.03928 else ((proporcao + 0.055) / 1.055) ** 2.4
