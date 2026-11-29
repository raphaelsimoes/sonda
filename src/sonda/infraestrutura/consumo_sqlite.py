"""Consumo diário de buscas da Data API, no SQLite (dados/sonda.db)."""

import sqlite3
from contextlib import AbstractContextManager
from datetime import date
from pathlib import Path

from sonda.infraestrutura.banco import transacao

_CRIAR_TABELA = """
CREATE TABLE IF NOT EXISTS consumo_busca (
    dia    TEXT PRIMARY KEY,
    buscas INTEGER NOT NULL
)
"""


class RegistroConsumoSqlite:
    """Implementa a porta RegistroConsumo; o dia é o da cota (horário do Pacífico)."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def buscas_do_dia(self, dia: date) -> int:
        with self._transacao() as conexao:
            linha = conexao.execute(
                "SELECT buscas FROM consumo_busca WHERE dia = ?", (dia.isoformat(),)
            ).fetchone()
        return linha[0] if linha else 0

    def somar_buscas(self, dia: date, quantidade: int) -> None:
        with self._transacao() as conexao:
            conexao.execute(
                "INSERT INTO consumo_busca (dia, buscas) VALUES (?, ?) "
                "ON CONFLICT(dia) DO UPDATE SET buscas = buscas + excluded.buscas",
                (dia.isoformat(), quantidade),
            )

    def _transacao(self) -> AbstractContextManager[sqlite3.Connection]:
        return transacao(self._caminho, _CRIAR_TABELA)
