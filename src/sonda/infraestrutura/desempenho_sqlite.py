"""Desempenho por vídeo (views, retenção, inscritos) de períodos já baixados, no SQLite."""

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.infraestrutura.banco import transacao

# Um período pode não ter nenhum vídeo; por isso o período baixado é registrado à parte,
# para distinguir "baixei e veio vazio" de "nunca baixei".
_CRIAR_PERIODOS = """
CREATE TABLE IF NOT EXISTS desempenho_periodo_baixado (
    inicio TEXT NOT NULL,
    fim    TEXT NOT NULL,
    PRIMARY KEY (inicio, fim)
)
"""
_CRIAR_LINHAS = """
CREATE TABLE IF NOT EXISTS desempenho_video_periodo (
    inicio             TEXT NOT NULL,
    fim                TEXT NOT NULL,
    video_id           TEXT NOT NULL,
    views              INTEGER NOT NULL,
    minutos_assistidos INTEGER NOT NULL,
    duracao_media      REAL NOT NULL,
    percentual_medio   REAL NOT NULL,
    inscritos_ganhos   INTEGER NOT NULL,
    tipo               TEXT,
    PRIMARY KEY (inicio, fim, video_id)
)
"""
_COLUNAS = (
    "video_id, views, minutos_assistidos, duracao_media, percentual_medio, inscritos_ganhos, tipo"
)


class RepositorioDesempenhoSqlite:
    """Implementa a porta RepositorioDesempenho."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None:
        periodo = (inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            conexao.execute(
                "DELETE FROM desempenho_video_periodo WHERE inicio = ? AND fim = ?", periodo
            )
            conexao.executemany(
                f"INSERT INTO desempenho_video_periodo (inicio, fim, {_COLUNAS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (*periodo, v.video_id, v.views, v.minutos_assistidos, v.duracao_media,
                     v.percentual_medio, v.inscritos_ganhos, v.tipo)
                    for v in videos
                ],
            )
            conexao.execute("INSERT OR IGNORE INTO desempenho_periodo_baixado VALUES (?, ?)", periodo)

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None:
        periodo = (inicio.isoformat(), fim.isoformat())
        with self._transacao() as conexao:
            baixado = conexao.execute(
                "SELECT 1 FROM desempenho_periodo_baixado WHERE inicio = ? AND fim = ?", periodo
            ).fetchone()
            if baixado is None:
                return None
            linhas = conexao.execute(
                f"SELECT {_COLUNAS} FROM desempenho_video_periodo "
                "WHERE inicio = ? AND fim = ? ORDER BY views DESC, video_id",
                periodo,
            ).fetchall()
        return [DesempenhoVideo(*linha) for linha in linhas]

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR_PERIODOS) as conexao:
            conexao.execute(_CRIAR_LINHAS)
            _acrescentar_tipo_se_faltar(conexao)
            yield conexao


def _acrescentar_tipo_se_faltar(conexao: sqlite3.Connection) -> None:
    """Bancos criados antes de a Sonda guardar o tipo do vídeo ganham a coluna, sem perder dados."""
    colunas = {linha[1] for linha in conexao.execute("PRAGMA table_info(desempenho_video_periodo)")}
    if "tipo" not in colunas:
        conexao.execute("ALTER TABLE desempenho_video_periodo ADD COLUMN tipo TEXT")
