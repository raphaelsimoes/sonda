"""Candidatos da descoberta e as decisões sobre eles, no SQLite (dados/sonda.db)."""

import json
import sqlite3
from contextlib import AbstractContextManager
from pathlib import Path

from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.modelos import Canal
from sonda.infraestrutura.banco import transacao

_CRIAR_TABELA = """
CREATE TABLE IF NOT EXISTS candidatos (
    posicao      INTEGER PRIMARY KEY AUTOINCREMENT,
    canal_id     TEXT NOT NULL UNIQUE,
    canal_nome   TEXT NOT NULL,
    video_id     TEXT NOT NULL,
    video_titulo TEXT NOT NULL,
    razao        REAL NOT NULL,
    termos       TEXT NOT NULL,
    decisao      TEXT NOT NULL
)
"""


class RepositorioCandidatosSqlite:
    """Implementa a porta RepositorioCandidatos; os termos ficam como lista JSON numa coluna."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def carregar(self) -> list[Candidato]:
        with self._transacao() as conexao:
            linhas = conexao.execute(
                "SELECT canal_id, canal_nome, video_id, video_titulo, razao, termos, decisao "
                "FROM candidatos ORDER BY posicao"
            ).fetchall()
        return [
            Candidato(
                canal=Canal(canal_id, canal_nome),
                video_id=video_id,
                video_titulo=video_titulo,
                razao=razao,
                termos=tuple(json.loads(termos)),
                decisao=Decisao(decisao),
            )
            for canal_id, canal_nome, video_id, video_titulo, razao, termos, decisao in linhas
        ]

    def salvar(self, candidatos: list[Candidato]) -> None:
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM candidatos")
            conexao.executemany(
                "INSERT INTO candidatos (canal_id, canal_nome, video_id, video_titulo, razao, "
                "termos, decisao) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        c.canal.id,
                        c.canal.nome,
                        c.video_id,
                        c.video_titulo,
                        c.razao,
                        json.dumps(list(c.termos), ensure_ascii=False),
                        c.decisao.value,
                    )
                    for c in candidatos
                ],
            )

    def _transacao(self) -> AbstractContextManager[sqlite3.Connection]:
        return transacao(self._caminho, _CRIAR_TABELA)
