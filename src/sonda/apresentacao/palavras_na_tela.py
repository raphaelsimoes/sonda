"""Palavras-chave da descoberta na janela: lista, cadastro, remoção e sugestões. Sem NiceGUI.

Mesma regra da CLI (`palavras adicionar|remover|sugerir`). Cadastrar e remover não gastam cota; só
ler os canais para sugerir (a leitura dos outliers) gasta, e a janela confirma o custo antes.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sonda.aplicacao.gerenciar_palavras import (
    PalavraForaDaLista,
    PalavraJaExiste,
    TermoInvalido,
    adicionar_palavra,
    listar_palavras,
    remover_palavra,
)
from sonda.aplicacao.portas import RepositorioPalavras
from sonda.aplicacao.sugerir_palavras import cadastrar_sugestoes
from sonda.dominio.modelos import Outlier
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.sugestoes import Sugestao, sugerir_termos
from sonda.dominio.tipo_video import TipoVideo

MINIMO_DE_TITULOS = 2
MAXIMO_DE_SUGESTOES = 10
TEXTO_DAS_SUGESTOES = (
    f"Sugestões: palavras que aparecem em {MINIMO_DE_TITULOS} ou mais títulos dos outliers longos da lista "
    "de acompanhamento (até 10). [pt?] = idioma incerto, confira antes de cadastrar."
)


@dataclass(frozen=True)
class LinhaDePalavra:
    chave: str  # idioma|termo: identifica a linha na tabela
    idioma: str
    termo: str


@dataclass(frozen=True)
class LinhaDeSugestao:
    numero: int
    termo: str
    idioma: str
    titulos: str


@dataclass(frozen=True)
class ResultadoDaPalavra:
    mensagem: str
    erro: bool = False


def linhas_de_palavras(repositorio: RepositorioPalavras) -> list[LinhaDePalavra]:
    return [LinhaDePalavra(f"{p.idioma}|{p.termo}", str(p.idioma), p.termo) for p in listar_palavras(repositorio)]


def resumo_das_palavras(repositorio: RepositorioPalavras) -> str:
    palavras = listar_palavras(repositorio)
    if not palavras:
        return "Nenhuma palavra cadastrada. Sem palavras, a descoberta não tem o que buscar."
    em_pt = sum(1 for p in palavras if p.idioma is Idioma.PT)
    cadastradas = "palavra cadastrada" if len(palavras) == 1 else "palavras cadastradas"
    return f"{len(palavras)} {cadastradas} ({em_pt} em português, {len(palavras) - em_pt} em inglês)."


def adicionar_da_tela(termo: str, idioma: Idioma, repositorio: RepositorioPalavras) -> ResultadoDaPalavra:
    try:
        palavra = adicionar_palavra(repositorio, termo, idioma)
    except (TermoInvalido, PalavraJaExiste) as erro:
        return ResultadoDaPalavra(str(erro), erro=True)
    return ResultadoDaPalavra(f"Adicionada: {_descrever(palavra)}")


def remover_da_tela(chaves: Sequence[str], repositorio: RepositorioPalavras) -> list[str]:
    linhas: list[str] = []
    for chave in dict.fromkeys(chaves):
        idioma, _, termo = chave.partition("|")
        try:
            linhas.append(f"Removida: {_descrever(remover_palavra(repositorio, termo, Idioma(idioma)))}")
        except PalavraForaDaLista as erro:
            linhas.append(str(erro))
    return linhas


def sugestoes_dos_outliers(outliers: Sequence[Outlier], repositorio: RepositorioPalavras) -> list[Sugestao]:
    """Só outliers longos: o título dos Shorts tem outro estilo e a busca é por vídeos longos."""
    titulos = [o.video.titulo for o in outliers if o.video.tipo is TipoVideo.LONGO]
    cadastradas = [palavra.termo for palavra in repositorio.carregar()]
    return sugerir_termos(titulos, cadastradas, MINIMO_DE_TITULOS, MAXIMO_DE_SUGESTOES)


def linhas_de_sugestoes(sugestoes: Sequence[Sugestao]) -> list[LinhaDeSugestao]:
    return [
        LinhaDeSugestao(
            numero, s.termo, str(s.idioma) if s.idioma else "pt?", "1 título" if s.titulos == 1 else f"{s.titulos} títulos"
        )
        for numero, s in enumerate(sugestoes, start=1)
    ]


def cadastrar_sugestoes_da_tela(
    sugestoes: Sequence[Sugestao], numeros: Sequence[int], repositorio: RepositorioPalavras
) -> list[str]:
    resultado = cadastrar_sugestoes(repositorio, sugestoes, numeros)
    linhas = [f"Cadastrada: {_descrever(palavra)}" for palavra in resultado.cadastradas]
    if resultado.ja_existiam:
        linhas.append(f"Já estavam cadastradas: {', '.join(resultado.ja_existiam)}")
    if resultado.invalidos:
        linhas.append(f"Ignorados (não são números da lista): {', '.join(str(n) for n in resultado.invalidos)}")
    return linhas


def _descrever(palavra: Palavra) -> str:
    return f"[{palavra.idioma}] {palavra.termo}"
