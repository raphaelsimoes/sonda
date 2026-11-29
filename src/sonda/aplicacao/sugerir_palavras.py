"""Casos de uso da bola de neve: sugerir palavras pelos títulos dos outliers e cadastrá-las."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.aplicacao.gerenciar_palavras import PalavraJaExiste, adicionar_palavra
from sonda.aplicacao.portas import FonteVideos, RepositorioPalavras
from sonda.dominio.modelos import Canal
from sonda.dominio.outliers import Limiares
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.sugestoes import Sugestao, sugerir_termos
from sonda.dominio.tipo_video import TipoVideo

IDIOMA_QUANDO_INCERTO = Idioma.PT  # o canal é em português


@dataclass(frozen=True)
class ResultadoCadastro:
    cadastradas: list[Palavra]
    ja_existiam: list[str]
    invalidos: list[int]


def sugerir_palavras(
    fonte: FonteVideos,
    canais: Sequence[Canal],
    palavras: RepositorioPalavras,
    limiares: Limiares,
    agora: datetime,
    minimo_titulos: int = 2,
    maximo: int = 10,
) -> list[Sugestao]:
    """Palavras repetidas nos títulos dos outliers longos dos canais, que ainda não estão cadastradas.

    Shorts ficam de fora: o título deles tem outro estilo e a busca é por vídeos longos.
    """
    outliers = calcular_outliers(fonte, [canal.id for canal in canais], limiares, agora)
    titulos = [o.video.titulo for o in outliers if o.video.tipo is TipoVideo.LONGO]
    cadastradas = [palavra.termo for palavra in palavras.carregar()]
    return sugerir_termos(titulos, cadastradas, minimo_titulos, maximo)


def cadastrar_sugestoes(
    repositorio: RepositorioPalavras,
    sugestoes: Sequence[Sugestao],
    escolhidas: Sequence[int],
) -> ResultadoCadastro:
    """Cadastra as sugestões pelos números (de 1 em diante); número inválido é devolvido, não barra."""
    cadastradas: list[Palavra] = []
    ja_existiam: list[str] = []
    invalidos: list[int] = []
    for numero in dict.fromkeys(escolhidas):
        if not 1 <= numero <= len(sugestoes):
            invalidos.append(numero)
            continue
        sugestao = sugestoes[numero - 1]
        try:
            palavra = adicionar_palavra(
                repositorio, sugestao.termo, sugestao.idioma or IDIOMA_QUANDO_INCERTO
            )
        except PalavraJaExiste:
            ja_existiam.append(sugestao.termo)
            continue
        cadastradas.append(palavra)
    return ResultadoCadastro(cadastradas, ja_existiam, invalidos)
