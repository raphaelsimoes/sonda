"""Curvas de retenção por vídeo e período já baixadas, no SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.infraestrutura.banco import transacao

# Uma curva pode vir sem pontos (vídeo sem dados); o registro à parte distingue "baixei e veio
# vazia" de "nunca baixei".
_CRIAR_CURVAS = """
CREATE TABLE IF NOT EXISTS retencao_baixada (
    video_id TEXT NOT NULL,
    inicio   TEXT NOT NULL,
    fim      TEXT NOT NULL,
    PRIMARY KEY (video_id, inicio, fim)
)
"""
_CRIAR_PONTOS = """
CREATE TABLE IF NOT EXISTS retencao_ponto (
    video_id           TEXT NOT NULL,
    inicio             TEXT NOT NULL,
    fim                TEXT NOT NULL,
    razao_do_video     REAL NOT NULL,
    audiencia          REAL NOT NULL,
    desempenho_relativo REAL,
    PRIMARY KEY (video_id, inicio, fim, razao_do_video)
)
"""


class RepositorioRetencaoSqlite:
    """Implementa a porta RepositorioRetencao."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def guardar(self, inicio: date, fim: date, curva: CurvaDeRetencao) -> None:
        chave = (curva.video_id, inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            conexao.execute(
                "DELETE FROM retencao_ponto WHERE video_id = ? AND inicio = ? AND fim = ?", chave
            )
            conexao.executemany(
                "INSERT INTO retencao_ponto VALUES (?, ?, ?, ?, ?, ?)",
                [(*chave, p.razao_do_video, p.audiencia, p.desempenho_relativo) for p in curva.pontos],
            )
            conexao.execute("INSERT OR IGNORE INTO retencao_baixada VALUES (?, ?, ?)", chave)

    def carregar(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao | None:
        chave = (video_id, inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            baixada = conexao.execute(
                "SELECT 1 FROM retencao_baixada WHERE video_id = ? AND inicio = ? AND fim = ?", chave
            ).fetchone()
            if baixada is None:
                return None
            linhas = conexao.execute(
                "SELECT razao_do_video, audiencia, desempenho_relativo FROM retencao_ponto "
                "WHERE video_id = ? AND inicio = ? AND fim = ? ORDER BY razao_do_video",
                chave,
            ).fetchall()
        return CurvaDeRetencao(video_id, [PontoDeRetencao(*linha) for linha in linhas])

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR_CURVAS) as conexao:
            conexao.execute(_CRIAR_PONTOS)
            yield conexao
