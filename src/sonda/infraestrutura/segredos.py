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


class SegredosEmArquivos:
    """Grava a chave e o client OAuth em config/segredos/ (a pasta que o Git ignora).

    Implementa GuardaDeSegredos. Nada é apagado: um client antigo é só renomeado.
    """

    NOME_DO_CLIENTE = "client_secret_sonda.json"

    def __init__(self, pasta: Path, caminho_chave: Path) -> None:
        self._pasta = pasta
        self._caminho_chave = caminho_chave

    def salvar_chave(self, chave: str) -> None:
        self._caminho_chave.parent.mkdir(parents=True, exist_ok=True)
        self._caminho_chave.write_text(chave + "\n", encoding="utf-8")

    def guardar_cliente(self, conteudo: str) -> None:
        self._pasta.mkdir(parents=True, exist_ok=True)
        (self._pasta / self.NOME_DO_CLIENTE).write_text(conteudo, encoding="utf-8")

    def quantos_clientes(self) -> int:
        return len(self._clientes())

    def arquivar_clientes(self) -> None:
        for cliente in self._clientes():
            cliente.rename(self._nome_livre(cliente))

    def _clientes(self) -> list[Path]:
        return sorted(self._pasta.glob("client_secret*.json"))

    def _nome_livre(self, cliente: Path) -> Path:
        """`<nome>.json.antigo`, ou com número se já houver: não casa com client_secret*.json."""
        destino = cliente.with_name(cliente.name + ".antigo")
        numero = 1
        while destino.exists():
            numero += 1
            destino = cliente.with_name(f"{cliente.name}.antigo{numero}")
        return destino
