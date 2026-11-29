"""Em quantos termos distintos cada canal apareceu na busca.

Canal que aparece em muitos termos é do nicho de verdade; o que aparece em um só
costuma ser vídeo de passagem. A janela de data não conta como aparição extra.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Achado:
    """Um vídeo devolvido por uma busca, com o canal dele."""

    video_id: str
    canal_id: str


def contar_aparicoes(
    achados_por_termo: Sequence[tuple[str, Sequence[Achado]]],
) -> dict[str, tuple[str, ...]]:
    """Termos distintos (sem diferenciar maiúsculas) em que cada canal apareceu, na ordem.

    Vários vídeos do mesmo canal no mesmo termo contam uma vez, e o mesmo termo buscado
    em dois idiomas também.
    """
    termos_por_canal: dict[str, dict[str, str]] = {}
    for termo, achados in achados_por_termo:
        chave = termo.casefold()
        for achado in achados:
            termos_por_canal.setdefault(achado.canal_id, {}).setdefault(chave, termo)
    return {canal_id: tuple(termos.values()) for canal_id, termos in termos_por_canal.items()}
