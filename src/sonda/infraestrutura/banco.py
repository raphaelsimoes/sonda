"""Acesso ao arquivo SQLite único da Sonda (dados/sonda.db)."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def transacao(caminho: Path, esquema: str) -> Iterator[sqlite3.Connection]:
    """Abre o banco (criando pasta, arquivo e tabela se faltarem).

    Confirma ao sair com sucesso, desfaz em erro e sempre fecha a conexão.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(caminho)) as conexao:
        with conexao:
            conexao.execute(esquema)
            yield conexao
