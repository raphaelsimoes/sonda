"""Fontes de tráfego por vídeo e período já baixadas, no SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.infraestrutura.banco import transacao

# O registro à parte distingue "baixei e não veio nenhuma fonte" de "nunca baixei".
_CRIAR_BAIXADOS = """
CREATE TABLE IF NOT EXISTS trafego_baixado (
    video_id TEXT NOT NULL,
    inicio   TEXT NOT NULL,
    fim      TEXT NOT NULL,
    PRIMARY KEY (video_id, inicio, fim)
)
"""
_CRIAR_FONTES = """
CREATE TABLE IF NOT EXISTS trafego_fonte (
    video_id           TEXT NOT NULL,
    inicio             TEXT NOT NULL,
    fim                TEXT NOT NULL,
    tipo               TEXT NOT NULL,
    views              INTEGER NOT NULL,
    minutos_assistidos INTEGER NOT NULL,
    PRIMARY KEY (video_id, inicio, fim, tipo)
)
"""


class RepositorioTrafegoSqlite:
    """Implementa a porta RepositorioTrafego."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def guardar(self, inicio: date, fim: date, trafego: TrafegoDoVideo) -> None:
        chave = (trafego.video_id, inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            conexao.execute(
                "DELETE FROM trafego_fonte WHERE video_id = ? AND inicio = ? AND fim = ?", chave
            )
            conexao.executemany(
                "INSERT INTO trafego_fonte VALUES (?, ?, ?, ?, ?, ?)",
                [(*chave, f.tipo, f.views, f.minutos_assistidos) for f in trafego.fontes],
            )
            conexao.execute("INSERT OR IGNORE INTO trafego_baixado VALUES (?, ?, ?)", chave)

    def carregar(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo | None:
        chave = (video_id, inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            baixado = conexao.execute(
                "SELECT 1 FROM trafego_baixado WHERE video_id = ? AND inicio = ? AND fim = ?", chave
            ).fetchone()
            if baixado is None:
                return None
            linhas = conexao.execute(
                "SELECT tipo, views, minutos_assistidos FROM trafego_fonte "
                "WHERE video_id = ? AND inicio = ? AND fim = ? ORDER BY views DESC, tipo",
                chave,
            ).fetchall()
        return TrafegoDoVideo(video_id, [FonteDeTrafego(*linha) for linha in linhas])

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR_BAIXADOS) as conexao:
            conexao.execute(_CRIAR_FONTES)
            yield conexao
