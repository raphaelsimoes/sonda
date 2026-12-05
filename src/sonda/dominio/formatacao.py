"""Formatos em português do Brasil, compartilhados pela tela de texto e pelos relatórios."""


def milhares(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def porcentagem(fracao: float) -> str:
    """De uma fração de 0 a 1 (0,0213 vira 2,1%)."""
    return f"{fracao * 100:.1f}".replace(".", ",") + "%"


def percentual(valor: float) -> str:
    """De um valor já em 0 a 100, sem casas (43,4 vira 43%)."""
    return f"{valor:.0f}%"


def duracao_mmss(segundos: float) -> str:
    total = round(segundos)
    return f"{total // 60}:{total % 60:02d}"
