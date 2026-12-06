"""O que o painel de detalhe de um vídeo mostra, em texto pronto: sem NiceGUI, testável sem janela.

Usa só o que já está baixado (o mesmo `RelatorioCanal` da tabela): abrir o detalhe não faz
consulta nova nem gasta cota.
"""

from dataclasses import dataclass, field

from sonda.aplicacao.atualizar_canal import LIMITE_DE_VIDEOS
from sonda.dominio.desempenho import rotulo_do_tipo
from sonda.dominio.formatacao import duracao_mmss, milhares, percentual, porcentagem
from sonda.dominio.fontes_de_trafego import rotulo_da_fonte
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.retencao import audiencia_em, maior_queda, momento_do_video, momentos_da_curva

SEM_DADO = "-"


@dataclass(frozen=True)
class LinhaDeRetencao:
    momento: str
    audiencia: str  # "50%"
    relativo: str  # "vs. parecidos": 50 = mediana de vídeos de duração parecida
    fracao: float  # 0 a 1, para a barra


@dataclass(frozen=True)
class LinhaDeFonte:
    fonte: str
    views: str
    parte: str  # % das views
    minutos: str
    fracao: float


@dataclass(frozen=True)
class DetalheDoVideo:
    titulo: str
    subtitulo: str
    numeros: list[tuple[str, str]]
    aviso_do_tipo: str | None = None
    retencao: list[LinhaDeRetencao] = field(default_factory=list)
    maior_queda: str | None = None
    aviso_da_retencao: str | None = None
    fontes: list[LinhaDeFonte] = field(default_factory=list)
    aviso_das_fontes: str | None = None


def montar_detalhe(relatorio: RelatorioCanal, video_id: str) -> DetalheDoVideo | None:
    posicao = next((i for i, v in enumerate(relatorio.videos) if v.video_id == video_id), None)
    if posicao is None:
        return None
    video = relatorio.videos[posicao]
    duracao = video.duracao.total_seconds() if video.duracao else None
    retencao, queda = _retencao(video, duracao)
    fontes = _fontes(video)
    return DetalheDoVideo(
        titulo=video.titulo,
        subtitulo=_subtitulo(video, duracao),
        numeros=_numeros(video),
        aviso_do_tipo=_aviso_do_tipo(video),
        retencao=retencao,
        maior_queda=queda,
        aviso_da_retencao=_aviso_da_retencao(relatorio, video, posicao),
        fontes=fontes,
        aviso_das_fontes=_aviso_das_fontes(relatorio, video, posicao),
    )


def _subtitulo(video: VideoDoRelatorio, duracao: float | None) -> str:
    partes = []
    if video.desempenho and video.desempenho.tipo:
        partes.append(rotulo_do_tipo(video.desempenho.tipo))
    if duracao is not None:
        partes.append(duracao_mmss(duracao))
    partes.append(f"https://youtu.be/{video.video_id}")
    return " · ".join(partes)


def _numeros(video: VideoDoRelatorio) -> list[tuple[str, str]]:
    alcance, desempenho = video.alcance, video.desempenho
    marca = "*" if alcance and alcance.poucos_dados else ""
    return [
        ("Impressões", milhares(alcance.impressoes) if alcance else SEM_DADO),
        ("CTR", porcentagem(alcance.ctr) + marca if alcance else SEM_DADO),
        ("Views", milhares(desempenho.views) if desempenho else SEM_DADO),
        ("Duração média", duracao_mmss(desempenho.duracao_media) if desempenho else SEM_DADO),
        ("Retenção média", percentual(desempenho.percentual_medio) if desempenho else SEM_DADO),
        ("Inscritos", milhares(desempenho.inscritos_ganhos) if desempenho else SEM_DADO),
    ]


def _aviso_do_tipo(video: VideoDoRelatorio) -> str | None:
    if video.desempenho and video.desempenho.tipo == "SHORTS":
        return "Short: duração e retenção são de outra escala; não compare com os vídeos longos."
    return None


def _retencao(video: VideoDoRelatorio, duracao: float | None) -> tuple[list[LinhaDeRetencao], str | None]:
    curva = video.retencao
    if curva is None or not curva.pontos:
        return [], None
    linhas = []
    for rotulo, razao in momentos_da_curva(duracao):
        perto = min(curva.pontos, key=lambda p: abs(p.razao_do_video - razao))
        audiencia = audiencia_em(curva, razao)
        relativo = SEM_DADO if perto.desempenho_relativo is None else f"{perto.desempenho_relativo * 100:.0f}"
        linhas.append(LinhaDeRetencao(rotulo, f"{audiencia * 100:.0f}%", relativo, max(0.0, min(1.0, audiencia))))
    queda = maior_queda(curva)
    texto = None
    if queda is not None:
        inicio, fim, tamanho = queda
        texto = (
            f"Maior queda: entre {momento_do_video(inicio, duracao)} e "
            f"{momento_do_video(fim, duracao)} ({tamanho * 100:.0f} pontos de audiência)."
        )
    return linhas, texto


def _fontes(video: VideoDoRelatorio) -> list[LinhaDeFonte]:
    trafego = video.trafego
    if trafego is None or not trafego.fontes:
        return []
    total = sum(f.views for f in trafego.fontes)
    return [
        LinhaDeFonte(
            fonte=rotulo_da_fonte(f.tipo),
            views=milhares(f.views),
            parte=porcentagem(f.views / total if total else 0.0),
            minutos=milhares(f.minutos_assistidos),
            fracao=f.views / total if total else 0.0,
        )
        for f in trafego.fontes
    ]


def _aviso_da_retencao(relatorio: RelatorioCanal, video: VideoDoRelatorio, posicao: int) -> str | None:
    curva = video.retencao
    if curva is not None:
        return None if curva.pontos else "O YouTube não devolveu pontos de retenção para este vídeo."
    return _por_que_falta(relatorio, video, posicao, "A retenção deste vídeo ainda não foi baixada.")


def _aviso_das_fontes(relatorio: RelatorioCanal, video: VideoDoRelatorio, posicao: int) -> str | None:
    trafego = video.trafego
    if trafego is not None:
        return None if trafego.fontes else "O YouTube não devolveu fontes de tráfego para este vídeo."
    return _por_que_falta(relatorio, video, posicao, "As fontes de tráfego deste vídeo ainda não foram baixadas.")


def _por_que_falta(relatorio: RelatorioCanal, video: VideoDoRelatorio, posicao: int, ainda_nao: str) -> str:
    if relatorio.sem_views(video):
        return "Vídeo sem views no período: o YouTube não devolve retenção nem fontes de tráfego."
    if posicao >= LIMITE_DE_VIDEOS:
        return f"Só os {LIMITE_DE_VIDEOS} mais vistos têm retenção e fontes baixadas; este vídeo ficou de fora."
    return f"{ainda_nao} Use Atualizar ou Tentar de novo."
