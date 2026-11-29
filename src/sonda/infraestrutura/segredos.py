"""Leitura dos segredos em config/segredos/ (fora do Git). Nunca imprimir o conteúdo."""

from pathlib import Path

from sonda.dominio.erros import ErroSonda


class ChaveAusente(ErroSonda):
    """A chave da Data API não foi encontrada ou está vazia."""


def ler_chave(caminho: Path) -> str:
    """Lê a chave de um arquivo de uma linha, sem BOM nem espaços nas pontas."""
    try:
        chave = caminho.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        raise ChaveAusente(
            f"Chave da Data API não encontrada. Salve a chave, numa linha, em: {caminho}"
        ) from None
    if not chave:
        raise ChaveAusente(f"O arquivo da chave está vazio: {caminho}")
    return chave
