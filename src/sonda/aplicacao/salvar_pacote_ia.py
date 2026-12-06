"""Salva o pacote de dados da "Ajuda da IA" como arquivo .md na pasta de relatórios."""

from pathlib import Path

from sonda.aplicacao.portas import GravadorDoPacoteDaIA
from sonda.dominio.erros import ErroSonda


def salvar_pacote_ia(gravador: GravadorDoPacoteDaIA, texto: str, nome_base: str) -> Path:
    """Devolve o caminho gravado; falha de disco ou de permissão vira mensagem em português."""
    try:
        return gravador.gravar_pacote_ia(texto, nome_base)
    except OSError as erro:
        motivo = erro.strerror or "o Windows recusou a gravação"
        raise ErroSonda(f"Não consegui salvar o pacote na pasta de relatórios: {motivo}.") from erro
