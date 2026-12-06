"""Palavras-chave da descoberta na janela: lista, cadastro, remoção e sugestões. Sem NiceGUI.

Mesma regra da CLI (`palavras adicionar|remover|sugerir`). Cadastrar e remover não gastam cota; só
ler os canais para sugerir (a leitura dos outliers) gasta, e a janela confirma o custo antes.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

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


TEXTO_DO_TEMA = (
    "Termos iniciais: sugestões pelo tema do seu canal, a partir dos títulos dos seus vídeos (os que se "
    "repetem) e do que você escrever aqui sobre o canal. Nada entra sozinho. O outro idioma você adiciona à mão."
)
TEXTO_SEM_SINAL = (
    "Sem sinal suficiente para sugerir. Responda \"Sobre o que é o seu canal?\" com 1 a 3 frases ou "
    "deixe o canal carregar os títulos (aba Meu canal)."
)
_FRASES = re.compile(r"[.!?\n]+")
DA_DESCRICAO = 0  # `titulos` zerado marca a sugestão que veio da descrição, não de títulos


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


def sugestoes_do_tema_do_canal(
    titulos_proprios: Sequence[str], descricao: str, repositorio: RepositorioPalavras
) -> list[Sugestao]:
    """Termos iniciais pelo tema do canal, por regras (sem IA e sem API).

    Os títulos dos vídeos do próprio canal entram como na bola de neve (termo em 2 títulos ou mais).
    O que o usuário escreveu sobre o canal serve de semente: cada frase conta e basta 1 aparição.
    """
    cadastradas = [palavra.termo for palavra in repositorio.carregar()]
    dos_titulos = sugerir_termos(titulos_proprios, cadastradas, MINIMO_DE_TITULOS, MAXIMO_DE_SUGESTOES)
    frases = [frase.strip() for frase in _FRASES.split(descricao) if frase.strip()]
    da_descricao = [
        replace(s, titulos=DA_DESCRICAO)
        for s in sugerir_termos(frases, cadastradas, 1, MAXIMO_DE_SUGESTOES)
    ]
    vistos = {s.termo.casefold() for s in dos_titulos}
    return [*dos_titulos, *(s for s in da_descricao if s.termo.casefold() not in vistos)]


def linhas_de_sugestoes(sugestoes: Sequence[Sugestao]) -> list[LinhaDeSugestao]:
    return [
        LinhaDeSugestao(
            numero, s.termo, str(s.idioma) if s.idioma else "pt?", _aparicoes(s.titulos)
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


def _aparicoes(titulos: int) -> str:
    if titulos == DA_DESCRICAO:
        return "da sua descrição"
    return "1 título" if titulos == 1 else f"{titulos} títulos"


def _descrever(palavra: Palavra) -> str:
    return f"[{palavra.idioma}] {palavra.termo}"
