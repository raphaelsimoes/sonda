"""Triagem de candidatos: views ÷ inscritos, sem ler o histórico do canal.

É só um pré-filtro para decidir quem vale a leitura a fundo; o outlier de verdade
continua sendo o cálculo por vizinhos no tempo (dominio/outliers.py).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sonda.dominio.modelos import Canal, Video
from sonda.dominio.tipo_video import TipoVideo


@dataclass(frozen=True)
class ItemTriagem:
    """O melhor vídeo de um canal (o que disparou o filtro), a razão e os termos que o acharam."""

    video: Video
    inscritos: int
    razao: float
    termos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Triagem:
    longos: list[ItemTriagem]
    shorts: list[ItemTriagem]
    sem_inscritos: list[Canal]


def triar(
    videos: Sequence[Video],
    inscritos_por_canal: Mapping[str, int | None],
    idade_minima_dias: int,
    agora: datetime,
    termos_por_canal: Mapping[str, tuple[str, ...]] | None = None,
    minimo_termos: int = 1,
) -> Triagem:
    """Ranqueia os canais pela melhor razão views ÷ inscritos, longos e Shorts à parte.

    Vídeos mais novos que a idade mínima são ignorados. Canais com inscritos ocultos,
    zerados ou desconhecidos ficam fora do ranking e vão para `sem_inscritos`.
    Na mesma razão, quem apareceu em mais termos distintos vem primeiro. Com
    `minimo_termos` maior que 1, canais que apareceram em menos termos saem (ruído).
    """
    termos = termos_por_canal or {}
    idade_minima = timedelta(days=idade_minima_dias)
    maduros = [video for video in videos if agora - video.publicado_em >= idade_minima]
    if minimo_termos > 1:
        maduros = [v for v in maduros if len(termos.get(v.canal_id, ())) >= minimo_termos]
    com_inscritos = [video for video in maduros if inscritos_por_canal.get(video.canal_id)]
    return Triagem(
        longos=_ranking(com_inscritos, inscritos_por_canal, termos, TipoVideo.LONGO),
        shorts=_ranking(com_inscritos, inscritos_por_canal, termos, TipoVideo.SHORT),
        sem_inscritos=_canais_sem_inscritos(maduros, inscritos_por_canal),
    )


def _ranking(
    videos: Sequence[Video],
    inscritos_por_canal: Mapping[str, int | None],
    termos_por_canal: Mapping[str, tuple[str, ...]],
    tipo: TipoVideo,
) -> list[ItemTriagem]:
    melhor_por_canal: dict[str, ItemTriagem] = {}
    for video in videos:
        if video.tipo != tipo:
            continue
        inscritos = inscritos_por_canal[video.canal_id]
        item = ItemTriagem(
            video, inscritos, video.views / inscritos, termos_por_canal.get(video.canal_id, ())
        )
        atual = melhor_por_canal.get(video.canal_id)
        if atual is None or item.razao > atual.razao:
            melhor_por_canal[video.canal_id] = item
    return sorted(
        melhor_por_canal.values(),
        key=lambda item: (item.razao, len(item.termos)),
        reverse=True,
    )


def _canais_sem_inscritos(
    videos: Sequence[Video], inscritos_por_canal: Mapping[str, int | None]
) -> list[Canal]:
    canais: dict[str, Canal] = {}
    for video in videos:
        if not inscritos_por_canal.get(video.canal_id):
            canais.setdefault(video.canal_id, Canal(video.canal_id, video.canal_nome))
    return list(canais.values())
