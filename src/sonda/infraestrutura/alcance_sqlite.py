"""Alcance diário dos vídeos (impressões e CTR), no SQLite (dados/sonda.db)."""

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from sonda.dominio.alcance import AlcanceDiario
from sonda.infraestrutura.banco import transacao

# Um dia pode ter zero linhas (nenhum vídeo com impressão); por isso o dia baixado é registrado
# à parte, senão a Sonda rebaixaria esse relatório em toda atualização.
_CRIAR_DIAS = """
CREATE TABLE IF NOT EXISTS alcance_dia_baixado (
    dia TEXT PRIMARY KEY
)
"""
_CRIAR_LINHAS = """
CREATE TABLE IF NOT EXISTS alcance_video_dia (
    dia        TEXT NOT NULL,
    video_id   TEXT NOT NULL,
    impressoes INTEGER NOT NULL,
    ctr        REAL NOT NULL,
    PRIMARY KEY (dia, video_id)
)
"""


class RepositorioAlcanceSqlite:
    """Implementa a porta RepositorioAlcance."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def dias_baixados(self) -> set[date]:
        with self._transacao() as conexao:
            linhas = conexao.execute("SELECT dia FROM alcance_dia_baixado").fetchall()
        return {date.fromisoformat(dia) for (dia,) in linhas}

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM alcance_video_dia WHERE dia = ?", (dia.isoformat(),))
            conexao.executemany(
                "INSERT INTO alcance_video_dia (dia, video_id, impressoes, ctr) VALUES (?, ?, ?, ?)",
                [(l.dia.isoformat(), l.video_id, l.impressoes, l.ctr) for l in linhas],
            )
            conexao.execute(
                "INSERT OR IGNORE INTO alcance_dia_baixado (dia) VALUES (?)", (dia.isoformat(),)
            )

    def carregar(self) -> list[AlcanceDiario]:
        with self._transacao() as conexao:
            linhas = conexao.execute(
                "SELECT dia, video_id, impressoes, ctr FROM alcance_video_dia ORDER BY dia, video_id"
            ).fetchall()
        return [AlcanceDiario(date.fromisoformat(d), v, i, c) for d, v, i, c in linhas]

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR_DIAS) as conexao:
            conexao.execute(_CRIAR_LINHAS)
            yield conexao
