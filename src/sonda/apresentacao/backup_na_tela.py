"""Os textos e o resultado do cartão "Backup" dos Ajustes: sem NiceGUI, para ser testado sem janela."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sonda.aplicacao.fazer_backup import fazer_backup
from sonda.aplicacao.portas import CopiadorDoBanco
from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.erros import ErroSonda
from sonda.dominio.formatacao import tamanho_de_arquivo

EXPLICACAO_DO_BACKUP = (
    "Copia o banco do app (lista de canais, palavras, candidatos, outliers lidos e ajustes) para a pasta "
    "dados/backups. Só o banco: suas chaves e o login não entram. Nenhum backup é apagado sozinho."
)
SEM_BACKUP = "Nenhum backup ainda."


@dataclass(frozen=True)
class ResultadoDoBackup:
    mensagem: str
    erro: bool = False
    pasta: Path | None = None
    ultimo: InfoDoBackup | None = None


def descrever_ultimo(info: InfoDoBackup | None) -> str:
    if info is None:
        return SEM_BACKUP
    return f"Último backup: {info.feito_em.astimezone():%d/%m/%Y, %H:%M} ({tamanho_de_arquivo(info.tamanho)})"


def fazer_backup_da_tela(copiador: CopiadorDoBanco, agora: datetime) -> ResultadoDoBackup:
    try:
        info = fazer_backup(copiador, agora)
    except ErroSonda as erro:
        return ResultadoDoBackup(str(erro), erro=True)
    return ResultadoDoBackup(f"Backup salvo em: {info.caminho}", pasta=info.caminho.parent, ultimo=info)
