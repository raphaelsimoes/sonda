"""Lista de acompanhamento em JSON (config/lista_acompanhamento.json)."""

import json
from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.config import ErroDeConfiguracao


class RepositorioListaJson:
    """Implementa a porta RepositorioLista num arquivo JSON legível e versionável."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def carregar(self) -> list[Canal]:
        if not self._caminho.exists():
            return []
        try:
            dados = json.loads(self._caminho.read_text(encoding="utf-8"))
        except json.JSONDecodeError as erro:
            raise ErroDeConfiguracao(f"JSON inválido em {self._caminho}: {erro}") from None
        return [Canal(id=canal["id"], nome=canal["nome"]) for canal in dados["canais"]]

    def salvar(self, canais: list[Canal]) -> None:
        dados = {"canais": [{"id": canal.id, "nome": canal.nome} for canal in canais]}
        texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
        self._caminho.write_text(texto, encoding="utf-8")
