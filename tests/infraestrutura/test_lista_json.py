from pathlib import Path

import pytest

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.config import ErroDeConfiguracao
from sonda.infraestrutura.lista_json import RepositorioListaJson


def test_sem_arquivo_a_lista_esta_vazia(tmp_path: Path) -> None:
    assert RepositorioListaJson(tmp_path / "lista.json").carregar() == []


def test_salva_e_carrega_mantendo_ordem_e_acentos(tmp_path: Path) -> None:
    caminho = tmp_path / "lista.json"
    canais = [Canal("UCb", "Gabinete do Indizível"), Canal("UCa", "Lopzin")]
    RepositorioListaJson(caminho).salvar(canais)
    assert RepositorioListaJson(caminho).carregar() == canais
    assert "Indizível" in caminho.read_text(encoding="utf-8")


def test_json_mal_escrito_vira_erro_de_configuracao(tmp_path: Path) -> None:
    caminho = tmp_path / "lista.json"
    caminho.write_text('{"canais": [', encoding="utf-8")
    with pytest.raises(ErroDeConfiguracao, match="lista.json"):
        RepositorioListaJson(caminho).carregar()
