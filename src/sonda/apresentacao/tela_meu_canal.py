"""O que a tela "Meu canal" mostra, em texto pronto: sem NiceGUI, para ser testado sem janela."""

from dataclasses import dataclass, field
from enum import Enum

from sonda.dominio.desempenho import rotulo_do_tipo
from sonda.dominio.formatacao import milhares, percentual, porcentagem
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio

SEM_DADO = "-"


class FiltroDeTipo(Enum):
    TODOS = "Todos"
    LONGOS = "Longos"
    SHORTS = "Shorts"


_TIPO_DO_FILTRO = {FiltroDeTipo.LONGOS: "VIDEO_ON_DEMAND", FiltroDeTipo.SHORTS: "SHORTS"}
_SEM_DESEMPENHO = "Views, duração e retenção ainda não foram baixadas."
_SEM_TITULOS = "Não consegui buscar os títulos; mostrei o ID de cada vídeo."
_INICIO_DO_INFORMATIVO = "Impressões registradas desde"
_TIPO_LONGO = "VIDEO_ON_DEMAND"
_CODIGO_DO_TIPO = {_TIPO_LONGO: "longo", "SHORTS": "short"}
_SEM_RESULTADO = {
    FiltroDeTipo.LONGOS: "Nenhum vídeo longo no período.",
    FiltroDeTipo.SHORTS: "Nenhum Short no período.",
}


@dataclass(frozen=True)
class LinhaDaTela:
    video_id: str  # não aparece na tabela: é o que o clique usa para abrir o detalhe
    titulo: str
    tipo: str
    impressoes: str
    ctr: str
    views: str
    retencao: str
    tipo_codigo: str = "outro"  # longo | short | outro: a etiqueta colorida da tabela
    retencao_valor: int = 0  # 0 a 100, para a barra de retenção


@dataclass(frozen=True)
class CartaoDeResumo:
    rotulo: str
    valor: str
    apoio: str


@dataclass(frozen=True)
class TelaMeuCanal:
    estado: str
    avisos: list[str] = field(default_factory=list)  # todos os avisos, em texto
    alertas: list[str] = field(default_factory=list)  # o subconjunto que pede ação
    cartoes: list[CartaoDeResumo] = field(default_factory=list)
    linhas: list[LinhaDaTela] = field(default_factory=list)
    mensagem_vazia: str | None = None


def montar_tela(relatorio: RelatorioCanal, filtro: FiltroDeTipo) -> TelaMeuCanal:
    escolhidos = [v for v in relatorio.videos if _passa_no_filtro(v, filtro)]
    return TelaMeuCanal(
        estado=(
            f"Dados de {relatorio.inicio:%d/%m/%Y} a {relatorio.fim:%d/%m/%Y} "
            f"· {relatorio.dias_cobertos} dias"
        ),
        avisos=_avisos(relatorio),
        alertas=_alertas(relatorio),
        cartoes=_cartoes(escolhidos),
        linhas=[_linha(v) for v in escolhidos],
        mensagem_vazia=None if escolhidos else _mensagem_vazia(relatorio, filtro),
    )


def titulos_dos_videos(relatorio: RelatorioCanal | None) -> list[str]:
    """Os títulos dos vídeos do canal, para outras abas; vazio se ainda não há relatório ou títulos."""
    if relatorio is None or not relatorio.titulos_disponiveis:
        return []
    return [video.titulo for video in relatorio.videos]


def _passa_no_filtro(video: VideoDoRelatorio, filtro: FiltroDeTipo) -> bool:
    if filtro is FiltroDeTipo.TODOS:
        return True
    return video.desempenho is not None and video.desempenho.tipo == _TIPO_DO_FILTRO[filtro]


def _linha(video: VideoDoRelatorio) -> LinhaDaTela:
    alcance, desempenho = video.alcance, video.desempenho
    marca = "*" if alcance and alcance.poucos_dados else ""
    return LinhaDaTela(
        video_id=video.video_id,
        titulo=video.titulo,
        tipo=rotulo_do_tipo(desempenho.tipo) if desempenho else SEM_DADO,
        impressoes=milhares(alcance.impressoes) if alcance else SEM_DADO,
        ctr=porcentagem(alcance.ctr) + marca if alcance else SEM_DADO,
        views=milhares(desempenho.views) if desempenho else SEM_DADO,
        retencao=percentual(desempenho.percentual_medio) if desempenho else SEM_DADO,
        tipo_codigo=_CODIGO_DO_TIPO.get(desempenho.tipo if desempenho else None, "outro"),
        retencao_valor=round(desempenho.percentual_medio) if desempenho else 0,
    )


def _cartoes(videos: list[VideoDoRelatorio]) -> list[CartaoDeResumo]:
    alcances = [v.alcance for v in videos if v.alcance]
    desempenhos = [v.desempenho for v in videos if v.desempenho]
    longos = [d for d in desempenhos if d.tipo == _TIPO_LONGO]
    views_dos_longos = sum(d.views for d in longos)
    impressoes = sum(a.impressoes for a in alcances)
    cliques = sum(a.cliques for a in alcances)
    return [
        CartaoDeResumo("Impressões", milhares(impressoes) if alcances else SEM_DADO, "no período"),
        CartaoDeResumo(
            "CTR médio",
            porcentagem(cliques / impressoes) if impressoes else SEM_DADO,
            "ponderado pelas impressões",
        ),
        CartaoDeResumo(
            "Views",
            milhares(sum(d.views for d in desempenhos)) if desempenhos else SEM_DADO,
            "1 vídeo" if len(desempenhos) == 1 else f"{len(desempenhos)} vídeos",
        ),
        CartaoDeResumo(
            "Retenção dos longos",
            # ponderada pelas views: um longo com 1 view não pode puxar a média do canal
            percentual(sum(d.percentual_medio * d.views for d in longos) / views_dos_longos)
            if views_dos_longos
            else SEM_DADO,
            "média ponderada pelas views",
        ),
    ]


def _mensagem_vazia(relatorio: RelatorioCanal, filtro: FiltroDeTipo) -> str:
    if not relatorio.videos:
        return "Nenhum vídeo teve impressões ou views nesse período."
    return _SEM_RESULTADO[filtro]


def _alertas(relatorio: RelatorioCanal) -> list[str]:
    """Todo aviso é alerta, menos o histórico curto de impressões, que só informa (como no desenho)."""
    return [a for a in _avisos(relatorio) if not a.startswith(_INICIO_DO_INFORMATIVO)]


def _avisos(relatorio: RelatorioCanal) -> list[str]:
    avisos = []
    primeiro = relatorio.primeiro_dia_com_impressoes
    if primeiro is not None and primeiro > relatorio.inicio:
        dias = (relatorio.fim - primeiro).days + 1
        avisos.append(
            f"{_INICIO_DO_INFORMATIVO} {primeiro:%d/%m/%Y} ({dias} dias); "
            "nos dias anteriores não houve nenhuma."
        )
    if not relatorio.desempenho_baixado:
        avisos.append(_SEM_DESEMPENHO)
    if not relatorio.titulos_disponiveis:
        avisos.append(_SEM_TITULOS)
    com_poucos_dados = [v.alcance for v in relatorio.videos if v.alcance and v.alcance.poucos_dados]
    if com_poucos_dados:
        avisos.append(
            f"Menos de {com_poucos_dados[0].limite_poucos_dados} impressões no período: "
            "o CTR ainda diz pouco."
        )
    return avisos
