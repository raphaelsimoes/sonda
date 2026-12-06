"""Casos de uso do backup do banco: fazer e consultar o último. Só o banco, nunca segredos."""

import sqlite3
from datetime import datetime

from sonda.aplicacao.portas import CopiadorDoBanco
from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.erros import ErroSonda


def fazer_backup(copiador: CopiadorDoBanco, agora: datetime) -> InfoDoBackup:
    """Copia o banco para `sonda_AAAA-MM-DD_HHMM.db` (horário local); falha vira mensagem em português."""
    nome = agora.astimezone().strftime("sonda_%Y-%m-%d_%H%M")
    try:
        return copiador.fazer(nome)
    except (OSError, sqlite3.Error) as erro:
        motivo = getattr(erro, "strerror", None) or str(erro) or "o Windows recusou a gravação"
        raise ErroSonda(f"Não consegui fazer o backup: {motivo}.") from erro


def ultimo_backup(copiador: CopiadorDoBanco) -> InfoDoBackup | None:
    return copiador.ultimo()
