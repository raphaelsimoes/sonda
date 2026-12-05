"""Fontes de tráfego de um vídeo (de onde vieram as views), como a Analytics API entrega."""

from dataclasses import dataclass

ROTULOS = {
    "ADVERTISING": "Anúncios",
    "ANNOTATION": "Anotações",
    "CAMPAIGN_CARD": "Cartões de campanha",
    "END_SCREEN": "Tela final de outro vídeo",
    "EXT_URL": "Sites externos",
    "HASHTAGS": "Páginas de hashtag",
    "LIVE_REDIRECT": "Redirecionamento de live",
    "NO_LINK_EMBEDDED": "Vídeo incorporado em outro site",
    "NO_LINK_OTHER": "Direto ou desconhecido",
    "NOTIFICATION": "Notificações e e-mails",
    "PLAYLIST": "Playlists",
    "PRODUCT_PAGE": "Página de produto",
    "PROMOTED": "Promoção do YouTube",
    "RELATED_VIDEO": "Vídeos relacionados",
    "SHORTS": "Feed de Shorts",
    "SOUND_PAGE": "Páginas de som",
    "SUBSCRIBER": "Inscritos (início e inscrições)",
    "VIDEO_REMIXES": "Remixes",
    "WATCH_WITH": "Watch With",
    "YT_CHANNEL": "Páginas de canal",
    "YT_OTHER_PAGE": "Outras páginas do YouTube",
    "YT_SEARCH": "Busca do YouTube",
}


def rotulo_da_fonte(tipo: str) -> str:
    """Nome em português; fonte nova do YouTube aparece com o código original."""
    return ROTULOS.get(tipo, tipo)


@dataclass(frozen=True)
class FonteDeTrafego:
    tipo: str  # insightTrafficSourceType
    views: int
    minutos_assistidos: int


@dataclass(frozen=True)
class TrafegoDoVideo:
    video_id: str
    fontes: list[FonteDeTrafego]  # das mais vistas para as menos vistas
