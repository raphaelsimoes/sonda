"""Lista de acompanhamento no SQLite (dados/sonda.db)."""

import sqlite3
from contextlib import AbstractContextManager
from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.banco import transacao

_CRIAR_TABELA = """
CREATE TABLE IF NOT EXISTS lista_acompanhamento (
    posicao INTEGER PRIMARY KEY AUTOINCREMENT,
    id      TEXT NOT NULL UNIQUE,
    nome    TEXT NOT NULL
)
"""


class RepositorioListaSqlite:
    """Implementa a porta RepositorioLista; o usuário nunca abre o arquivo."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def carregar(self) -> list[Canal]:
        with self._transacao() as conexao:
            linhas = conexao.execute(
                "SELECT id, nome FROM lista_acompanhamento ORDER BY posicao"
            ).fetchall()
        return [Canal(id=id_, nome=nome) for id_, nome in linhas]

    def salvar(self, canais: list[Canal]) -> None:
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM lista_acompanhamento")
            conexao.executemany(
                "INSERT INTO lista_acompanhamento (id, nome) VALUES (?, ?)",
                [(canal.id, canal.nome) for canal in canais],
            )

    def _transacao(self) -> AbstractContextManager[sqlite3.Connection]:
        return transacao(self._caminho, _CRIAR_TABELA)
