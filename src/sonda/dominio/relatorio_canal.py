"""Relatório do canal: o funil de cada vídeo com retenção e fontes de tráfego, quando baixados."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.fontes_de_trafego import TrafegoDoVideo
from sonda.dominio.resumo_alcance import ResumoAlcance
from sonda.dominio.retencao import CurvaDeRetencao


@dataclass(frozen=True)
class VideoDoRelatorio:
    video_id: str
    titulo: str
    duracao: timedelta | None  # None: sem Data API, ou vídeo que ela não conhece
    alcance: ResumoAlcance | None  # None: nenhuma impressão no período
    desempenho: DesempenhoVideo | None  # None: não baixado, ou sem views no período
    retencao: CurvaDeRetencao | None  # None: ainda não baixada
    trafego: TrafegoDoVideo | None  # None: ainda não baixado


@dataclass(frozen=True)
class RelatorioCanal:
    gerado_em: datetime
    inicio: date
    fim: date
    videos: list[VideoDoRelatorio]  # dos mais vistos para os menos vistos
    titulos_disponiveis: bool
    desempenho_baixado: bool
    primeiro_dia_com_impressoes: date | None

    @property
    def dias_cobertos(self) -> int:
        return (self.fim - self.inicio).days + 1

    def sem_views(self, video: VideoDoRelatorio) -> bool:
        """Desempenho já baixado e o vídeo não veio nele: a API não devolve vídeo sem views."""
        return self.desempenho_baixado and video.desempenho is None

    def retencao_pendente(self, video: VideoDoRelatorio) -> bool:
        return video.retencao is None and not self.sem_views(video)

    def trafego_pendente(self, video: VideoDoRelatorio) -> bool:
        return video.trafego is None and not self.sem_views(video)
