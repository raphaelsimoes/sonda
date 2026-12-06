"""Ajustes do usuário (chave e valor) no SQLite: o que ele muda pelo app, nunca em arquivo."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sonda.infraestrutura.banco import transacao

_CRIAR = """
CREATE TABLE IF NOT EXISTS ajustes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
)
"""


class RepositorioAjustesSqlite:
    """Implementa a porta RepositorioAjustes."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def ler(self, chave: str) -> str | None:
        with self._transacao() as conexao:
            linha = conexao.execute("SELECT valor FROM ajustes WHERE chave = ?", (chave,)).fetchone()
        return None if linha is None else str(linha[0])

    def gravar(self, chave: str, valor: str) -> None:
        with self._transacao() as conexao:
            conexao.execute(
                "INSERT INTO ajustes (chave, valor) VALUES (?, ?) "
                "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
                (chave, valor),
            )

    def apagar(self, chave: str) -> None:
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM ajustes WHERE chave = ?", (chave,))

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR) as conexao:
            yield conexao
