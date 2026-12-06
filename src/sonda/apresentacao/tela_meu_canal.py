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


@dataclass(frozen=True)
class TelaMeuCanal:
    estado: str
    avisos: list[str] = field(default_factory=list)
    linhas: list[LinhaDaTela] = field(default_factory=list)
    mensagem_vazia: str | None = None


def montar_tela(relatorio: RelatorioCanal, filtro: FiltroDeTipo) -> TelaMeuCanal:
    escolhidos = [v for v in relatorio.videos if _passa_no_filtro(v, filtro)]
    return TelaMeuCanal(
        estado=(
            f"Dados de {relatorio.inicio:%d/%m/%Y} a {relatorio.fim:%d/%m/%Y} "
            f"({relatorio.dias_cobertos} dias)"
        ),
        avisos=_avisos(relatorio),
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
    )


def _mensagem_vazia(relatorio: RelatorioCanal, filtro: FiltroDeTipo) -> str:
    if not relatorio.videos:
        return "Nenhum vídeo teve impressões ou views nesse período."
    return _SEM_RESULTADO[filtro]


def _avisos(relatorio: RelatorioCanal) -> list[str]:
    avisos = []
    primeiro = relatorio.primeiro_dia_com_impressoes
    if primeiro is not None and primeiro > relatorio.inicio:
        dias = (relatorio.fim - primeiro).days + 1
        avisos.append(
            f"Impressões registradas desde {primeiro:%d/%m/%Y} ({dias} dias); "
            "nos dias anteriores não houve nenhuma."
        )
    if not relatorio.desempenho_baixado:
        avisos.append("Views, duração e retenção ainda não foram baixadas.")
    if not relatorio.titulos_disponiveis:
        avisos.append("Não consegui buscar os títulos; mostrei o ID de cada vídeo.")
    com_poucos_dados = [v.alcance for v in relatorio.videos if v.alcance and v.alcance.poucos_dados]
    if com_poucos_dados:
        avisos.append(
            f"Menos de {com_poucos_dados[0].limite_poucos_dados} impressões no período: "
            "o CTR ainda diz pouco."
        )
    return avisos
