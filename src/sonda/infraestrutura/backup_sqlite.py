"""Backup do banco (dados/sonda.db) pela API de backup do SQLite.

Copia SÓ o banco, para `dados/backups/`: nunca config/segredos nem o certificado. A cópia é
consistente mesmo com o banco aberto. Nunca sobrescreve nem apaga backup.
"""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.erros import ErroSonda

_EXTENSAO = ".db"


class BackupDoBancoSqlite:
    """Implementa a porta CopiadorDoBanco."""

    def __init__(self, banco: Path, pasta: Path) -> None:
        self._banco = banco
        self._pasta = pasta

    def fazer(self, nome_base: str) -> InfoDoBackup:
        if not self._banco.exists():  # abrir criaria um banco vazio e o "backup" seria de nada
            raise ErroSonda("Ainda não há banco para copiar: use o app um pouco antes de fazer o backup.")
        self._pasta.mkdir(parents=True, exist_ok=True)
        destino = self._pasta / f"{self._base_livre(nome_base)}{_EXTENSAO}"
        try:
            with closing(sqlite3.connect(self._banco)) as origem, closing(sqlite3.connect(destino)) as copia:
                origem.backup(copia)
        except BaseException:
            destino.unlink(missing_ok=True)  # só o arquivo parcial que acabamos de criar
            raise
        return _info(destino)

    def ultimo(self) -> InfoDoBackup | None:
        if not self._pasta.is_dir():
            return None
        arquivos = [a for a in self._pasta.iterdir() if a.is_file() and a.suffix == _EXTENSAO]
        return _info(max(arquivos, key=lambda a: a.stat().st_mtime)) if arquivos else None

    def _base_livre(self, base: str) -> str:
        candidata, numero = base, 1
        while (self._pasta / f"{candidata}{_EXTENSAO}").exists():
            numero += 1
            candidata = f"{base}_{numero}"
        return candidata


def _info(arquivo: Path) -> InfoDoBackup:
    estado = arquivo.stat()
    return InfoDoBackup(arquivo, datetime.fromtimestamp(estado.st_mtime).astimezone(), estado.st_size)
