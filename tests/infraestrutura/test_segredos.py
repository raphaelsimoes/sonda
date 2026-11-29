from pathlib import Path

import pytest

from sonda.infraestrutura.segredos import ChaveAusente, ler_chave


def test_le_a_chave_sem_bom_nem_quebra_de_linha(tmp_path: Path) -> None:
    caminho = tmp_path / "chave.txt"
    caminho.write_text("\ufeffAIzaChaveDeTeste\r\n", encoding="utf-8")
    assert ler_chave(caminho) == "AIzaChaveDeTeste"


def test_arquivo_inexistente_explica_onde_salvar(tmp_path: Path) -> None:
    with pytest.raises(ChaveAusente, match="chave.txt"):
        ler_chave(tmp_path / "chave.txt")


def test_arquivo_vazio_e_chave_ausente(tmp_path: Path) -> None:
    caminho = tmp_path / "chave.txt"
    caminho.write_text("  \n", encoding="utf-8")
    with pytest.raises(ChaveAusente, match="vazio"):
        ler_chave(caminho)

