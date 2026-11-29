"""Sugestão de termos de busca a partir de títulos de vídeo, por regras (sem IA).

Ideia 6 (bola de neve): as palavras que mais se repetem nos títulos dos outliers viram
sugestões de palavra-chave. O mesmo extrator serve à primeira configuração do app.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from sonda.dominio.palavras import Idioma

# Sem acento e em minúsculas, como as chaves de comparação.
PALAVRAS_VAZIAS_PT = frozenset(
    """a o as os um uma uns umas de da do das dos em na no nas nos por para pra com sem sobre
    entre ate e ou mas que se como mais menos muito muita muitos muitas ja nao sim eh sao foi era
    ser ter tem tinha ha seu sua seus suas meu minha isso isto esse essa esses essas este esta
    estes estas aquele aquela ao aos num numa pelo pela pelos pelas quando onde quem qual quais
    porque tambem so todo toda todos todas vez vezes ainda depois antes voce voces eu ele ela
    eles elas me te lhe vai vou pode podem fazer faz tudo nada algo cada outro outra outros
    outras mesmo mesma apos durante contra hoje agora aqui ali assim entao""".split()
)
PALAVRAS_VAZIAS_EN = frozenset(
    """the a an and or but of to in on at for with without about from by as is are was were be
    been it its this that these those you your i we they he she his her their our my not no yes
    do does did how what why who when where which all more most than then so if can will just
    into out up down over under after before have has had here there now today every any some
    such only also too very like one""".split()
)
_SO_PT = PALAVRAS_VAZIAS_PT - PALAVRAS_VAZIAS_EN
_SO_EN = PALAVRAS_VAZIAS_EN - PALAVRAS_VAZIAS_PT
_VAZIAS = PALAVRAS_VAZIAS_PT | PALAVRAS_VAZIAS_EN

_SEPARADORES = re.compile(r"[:;,.!?()\[\]{}\"“”|/\\–—-]+")
_PALAVRA = re.compile(r"[^\W_]+")
_TAMANHO_MAXIMO_DA_EXPRESSAO = 3
_TAMANHO_MINIMO_DA_PALAVRA = 3

Expressao = tuple[str, ...]


@dataclass(frozen=True)
class Sugestao:
    """Termo sugerido, em quantos títulos apareceu e o idioma provável (None se incerto)."""

    termo: str
    titulos: int
    idioma: Idioma | None


def sugerir_termos(
    titulos: Sequence[str],
    ja_cadastrados: Collection[str] = (),
    minimo_titulos: int = 2,
    maximo: int = 10,
) -> list[Sugestao]:
    """Palavras e expressões de 1 a 3 palavras que aparecem em vários títulos.

    Conta por título (repetir a palavra no mesmo título vale uma vez); ignora acento e caixa;
    a pontuação separa trechos; palavra vazia não começa nem termina a expressão. Uma expressão
    engole a parte solta que aparece o mesmo número de vezes. Termos já cadastrados, ou
    contidos num cadastrado, não voltam.
    """
    contagem: Counter[Expressao] = Counter()
    grafia: dict[Expressao, str] = {}
    votos: dict[Expressao, Counter[Idioma]] = {}
    for titulo in titulos:
        idioma_do_titulo = _idioma_do_titulo(titulo)
        encontradas: dict[Expressao, str] = {}
        for trecho in _trechos(titulo):
            encontradas.update(_expressoes(trecho))
        for chave, original in encontradas.items():
            contagem[chave] += 1
            grafia.setdefault(chave, original)
            if idioma_do_titulo is not None:
                votos.setdefault(chave, Counter())[idioma_do_titulo] += 1
    candidatas = {c for c, quantidade in contagem.items() if quantidade >= minimo_titulos}
    candidatas -= _engolidas(candidatas, contagem)
    candidatas -= _ja_cadastradas(candidatas, ja_cadastrados)
    ordenadas = sorted(candidatas, key=lambda c: (-contagem[c], -len(c), " ".join(c)))
    return [
        Sugestao(grafia[chave], contagem[chave], _idioma_mais_votado(votos.get(chave)))
        for chave in ordenadas[:maximo]
    ]


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def _trechos(titulo: str) -> list[list[tuple[str, str]]]:
    """Cada trecho (separado por pontuação) vira uma lista de (chave sem acento, grafia)."""
    trechos = []
    for pedaco in _SEPARADORES.split(titulo):
        palavras = [(_sem_acento(p), p.casefold()) for p in _PALAVRA.findall(pedaco)]
        if palavras:
            trechos.append(palavras)
    return trechos


def _e_conteudo(chave: str) -> bool:
    return (
        len(chave) >= _TAMANHO_MINIMO_DA_PALAVRA
        and any(c.isalpha() for c in chave)
        and chave not in _VAZIAS
    )


def _expressoes(trecho: list[tuple[str, str]]) -> dict[Expressao, str]:
    achadas: dict[Expressao, str] = {}
    for inicio in range(len(trecho)):
        for tamanho in range(1, _TAMANHO_MAXIMO_DA_EXPRESSAO + 1):
            fim = inicio + tamanho
            if fim > len(trecho):
                break
            janela = trecho[inicio:fim]
            if _e_conteudo(janela[0][0]) and _e_conteudo(janela[-1][0]):
                achadas.setdefault(
                    tuple(chave for chave, _ in janela), " ".join(o for _, o in janela)
                )
    return achadas


def _contem(maior: Expressao, menor: Expressao) -> bool:
    return any(
        maior[i : i + len(menor)] == menor for i in range(len(maior) - len(menor) + 1)
    )


def _engolidas(candidatas: set[Expressao], contagem: Counter[Expressao]) -> set[Expressao]:
    """Partes de uma expressão maior que aparece nos mesmos títulos (mesma contagem)."""
    return {
        menor
        for menor in candidatas
        for maior in candidatas
        if len(maior) > len(menor)
        and contagem[maior] == contagem[menor]
        and _contem(maior, menor)
    }


def _ja_cadastradas(candidatas: set[Expressao], ja_cadastrados: Collection[str]) -> set[Expressao]:
    cadastradas = [
        tuple(_sem_acento(palavra) for palavra in _PALAVRA.findall(termo))
        for termo in ja_cadastrados
    ]
    return {c for c in candidatas if any(_contem(cadastrada, c) for cadastrada in cadastradas)}


def _idioma_do_titulo(titulo: str) -> Idioma | None:
    chaves = [_sem_acento(palavra) for palavra in _PALAVRA.findall(titulo)]
    em_portugues = sum(1 for chave in chaves if chave in _SO_PT)
    em_ingles = sum(1 for chave in chaves if chave in _SO_EN)
    if em_portugues > em_ingles:
        return Idioma.PT
    if em_ingles > em_portugues:
        return Idioma.EN
    return None


def _idioma_mais_votado(votos: Counter[Idioma] | None) -> Idioma | None:
    if not votos:
        return None
    em_portugues, em_ingles = votos[Idioma.PT], votos[Idioma.EN]
    if em_portugues == em_ingles:
        return None
    return Idioma.PT if em_portugues > em_ingles else Idioma.EN
