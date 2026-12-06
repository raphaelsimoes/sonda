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


def tamanho_de_arquivo(bytes_: int) -> str:
    """900 B, 380 KB, 1,5 MB: uma casa só quando não é exato (vírgula, como no resto da tela)."""
    if bytes_ < 1024:
        return f"{bytes_} B"
    for unidade, base in (("KB", 1024), ("MB", 1024**2), ("GB", 1024**3)):
        if bytes_ < base * 1024 or unidade == "GB":
            valor = round(bytes_ / base, 1)
            texto = f"{valor:.0f}" if valor == int(valor) else f"{valor:.1f}".replace(".", ",")
            return f"{texto} {unidade}"
    raise AssertionError("inalcançável")
