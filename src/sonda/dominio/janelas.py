"""Janelas de data para fatiar a busca (publishedAfter e publishedBefore).

Cada janela mostra canais diferentes, e canais pequenos aparecem. O início vale
e o fim não: as janelas são contíguas, sem sobreposição e sem buracos.
"""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime

MESES_POR_TRIMESTRE = 3


@dataclass(frozen=True)
class Janela:
    inicio: datetime
    fim: datetime


def gerar_janelas(inicio: date, fim: date, meses: int = MESES_POR_TRIMESTRE) -> list[Janela]:
    """Janelas de `meses` meses entre as duas datas; a última é cortada no fim do período."""
    if meses < 1:
        raise ValueError("A janela precisa ter ao menos 1 mês.")
    if fim < inicio:
        raise ValueError(f"O fim ({fim}) não pode ser antes do início ({inicio}).")
    janelas: list[Janela] = []
    comeco, passo = inicio, 1
    while comeco < fim:
        termino = min(_somar_meses(inicio, passo * meses), fim)
        janelas.append(Janela(_meia_noite(comeco), _meia_noite(termino)))
        comeco, passo = termino, passo + 1
    return janelas


def janelas_recentes(
    hoje: date, ultimos_meses: int, janela_meses: int = MESES_POR_TRIMESTRE
) -> list[Janela]:
    """Janelas que cobrem os últimos `ultimos_meses` meses, terminando em `hoje`."""
    if ultimos_meses < 1:
        raise ValueError("O período precisa ter ao menos 1 mês.")
    return gerar_janelas(_somar_meses(hoje, -ultimos_meses), hoje, janela_meses)


def _somar_meses(data: date, meses: int) -> date:
    """Soma meses ajustando o dia ao tamanho do mês de chegada (31/01 + 1 mês = 28/02)."""
    indice = data.year * 12 + (data.month - 1) + meses
    ano, mes = divmod(indice, 12)
    mes += 1
    dia = min(data.day, calendar.monthrange(ano, mes)[1])
    return date(ano, mes, dia)


def _meia_noite(data: date) -> datetime:
    return datetime(data.year, data.month, data.day, tzinfo=UTC)
