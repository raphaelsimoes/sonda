"""Palavras-chave da descoberta no SQLite (dados/sonda.db)."""

import sqlite3
from contextlib import AbstractContextManager
from pathlib import Path

from sonda.dominio.palavras import Idioma, Palavra
from sonda.infraestrutura.banco import transacao

_CRIAR_TABELA = """
CREATE TABLE IF NOT EXISTS palavras (
    posicao INTEGER PRIMARY KEY AUTOINCREMENT,
    termo   TEXT NOT NULL,
    idioma  TEXT NOT NULL,
    UNIQUE (termo, idioma)
)
"""


class RepositorioPalavrasSqlite:
    """Implementa a porta RepositorioPalavras."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def carregar(self) -> list[Palavra]:
        with self._transacao() as conexao:
            linhas = conexao.execute("SELECT termo, idioma FROM palavras ORDER BY posicao")
            return [Palavra(termo, Idioma(idioma)) for termo, idioma in linhas.fetchall()]

    def salvar(self, palavras: list[Palavra]) -> None:
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM palavras")
            conexao.executemany(
                "INSERT INTO palavras (termo, idioma) VALUES (?, ?)",
                [(palavra.termo, palavra.idioma.value) for palavra in palavras],
            )

    def _transacao(self) -> AbstractContextManager[sqlite3.Connection]:
        return transacao(self._caminho, _CRIAR_TABELA)
