"""Resumo do alcance por vídeo: impressões, cliques e CTR de um período."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from sonda.dominio.alcance import AlcanceDiario

# Abaixo disso o CTR oscila demais para dizer algo (poucos cliques decidem o resultado).
LIMITE_POUCOS_DADOS = 100


@dataclass(frozen=True)
class ResumoAlcance:
    video_id: str
    impressoes: int
    cliques: int
    ctr: float  # fração de 0 a 1, ponderada pelas impressões

    @property
    def poucos_dados(self) -> bool:
        return self.impressoes < LIMITE_POUCOS_DADOS


def resumir_alcance(linhas: Iterable[AlcanceDiario]) -> list[ResumoAlcance]:
    """Soma por vídeo; o CTR do período é cliques ÷ impressões, não a média dos CTRs diários."""
    impressoes: dict[str, int] = defaultdict(int)
    cliques: dict[str, int] = defaultdict(int)
    for linha in linhas:
        impressoes[linha.video_id] += linha.impressoes
        # Impressões × CTR dá sempre um inteiro (conferido nos dados reais); round tira o ruído.
        cliques[linha.video_id] += round(linha.impressoes * linha.ctr)
    resumos = [
        ResumoAlcance(
            video_id=video_id,
            impressoes=total,
            cliques=cliques[video_id],
            ctr=cliques[video_id] / total if total else 0.0,
        )
        for video_id, total in impressoes.items()
    ]
    return sorted(resumos, key=lambda r: (-r.impressoes, r.video_id))
