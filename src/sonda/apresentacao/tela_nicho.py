"""O que a aba "Nicho" mostra, em texto pronto: sem NiceGUI, para ser testado sem janela."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from sonda.apresentacao.tela_meu_canal import CartaoDeResumo, FiltroDeTipo
from sonda.dominio.formatacao import milhares
from sonda.dominio.modelos import Canal, Outlier
from sonda.dominio.tipo_video import TipoVideo

UNIDADES_POR_CANAL = 9  # canal de ~200 vídeos (requisitos, seção 4); estimativa, não garantia
COTA_GERAL_POR_DIA = 10_000

_TIPO_DO_FILTRO = {FiltroDeTipo.LONGOS: TipoVideo.LONGO, FiltroDeTipo.SHORTS: TipoVideo.SHORT}
_SEM_RESULTADO = {FiltroDeTipo.LONGOS: "Nenhum outlier longo.", FiltroDeTipo.SHORTS: "Nenhum outlier Short."}


@dataclass(frozen=True)
class LinhaDeCanal:
    id: str
    nome: str


@dataclass(frozen=True)
class LinhaDeOutlier:
    video_id: str
    razao: str
    tipo: str
    views: str
    data: str
    canal: str
    titulo: str
    tipo_codigo: str = "longo"  # longo | short: a etiqueta colorida da tabela


@dataclass(frozen=True)
class TelaNicho:
    resumo_da_lista: str
    canais: list[LinhaDeCanal] = field(default_factory=list)
    linhas: list[LinhaDeOutlier] = field(default_factory=list)
    mensagem_vazia: str | None = None
    cartoes: list[CartaoDeResumo] = field(default_factory=list)
    nota_da_lista: str | None = None  # a lista mudou depois da última leitura


NOTA_DA_LISTA_MUDADA = "A lista mudou depois desta leitura; leia de novo para incluir as mudanças."


def montar_tela_nicho(
    canais: Sequence[Canal],
    outliers: Sequence[Outlier] | None,
    filtro: FiltroDeTipo,
    lidos_em: datetime | None = None,
    canais_lidos: Collection[str] | None = None,
) -> TelaNicho:
    """`outliers` None = nunca lidos (a tela abre sem gastar cota); senão é a última leitura guardada."""
    lista = [LinhaDeCanal(c.id, c.nome) for c in canais]
    resumo = _resumo_da_lista(len(lista))
    cartoes = [
        CartaoDeResumo("Canais na lista", str(len(lista)), "em acompanhamento"),
        CartaoDeResumo(
            "Outliers achados",
            "-" if outliers is None else str(len(outliers)),
            "ainda não lido" if lidos_em is None else f"lido em {lidos_em.astimezone():%d/%m/%Y, %H:%M}",
        ),
    ]
    mudou = canais_lidos is not None and {c.id for c in canais} != set(canais_lidos)
    nota = NOTA_DA_LISTA_MUDADA if mudou and outliers is not None else None
    if not lista or outliers is None:
        aviso = None if not lista else "Os outliers ainda não foram calculados. Clique em Ver outliers."
        return TelaNicho(resumo, lista, [], aviso, cartoes, nota)
    escolhidos = [o for o in outliers if filtro is FiltroDeTipo.TODOS or o.video.tipo == _TIPO_DO_FILTRO[filtro]]
    return TelaNicho(
        resumo, lista, [_linha(o) for o in escolhidos],
        None if escolhidos else _mensagem_vazia(outliers, filtro), cartoes, nota,
    )


def texto_da_confirmacao(quantos_canais: int) -> str:
    unidades = quantos_canais * UNIDADES_POR_CANAL
    return (
        f"Ver outliers lê o histórico de {_canais(quantos_canais)} da lista na Data API: cerca de "
        f"{milhares(unidades)} unidades da cota geral ({milhares(COTA_GERAL_POR_DIA)} por dia), "
        "estimando 9 por canal. Não usa a cota de busca. Pode levar alguns minutos."
    )


def _resumo_da_lista(quantos: int) -> str:
    if quantos == 0:
        return "A lista de acompanhamento está vazia."
    return f"{_canais(quantos)} na lista de acompanhamento."


def _canais(quantos: int) -> str:
    return "1 canal" if quantos == 1 else f"{quantos} canais"


def _mensagem_vazia(outliers: Sequence[Outlier], filtro: FiltroDeTipo) -> str:
    if not outliers:
        return "Nenhum outlier encontrado nos canais da lista."
    return _SEM_RESULTADO[filtro]


def _linha(outlier: Outlier) -> LinhaDeOutlier:
    video = outlier.video
    return LinhaDeOutlier(
        video_id=video.id,
        razao=f"{outlier.razao:.1f}".replace(".", ",") + "x",
        tipo="Short" if video.tipo is TipoVideo.SHORT else "Longo",
        views=milhares(video.views),
        data=f"{video.publicado_em:%d/%m/%Y}",
        canal=video.canal_nome,
        titulo=video.titulo,
        tipo_codigo="short" if video.tipo is TipoVideo.SHORT else "longo",
    )
