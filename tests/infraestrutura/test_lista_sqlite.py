from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite


def test_banco_novo_tem_lista_vazia(tmp_path: Path) -> None:
    assert RepositorioListaSqlite(tmp_path / "sonda.db").carregar() == []


def test_salva_e_carrega_mantendo_ordem_e_acentos(tmp_path: Path) -> None:
    canais = [Canal("UCb", "Gabinete do Indizível"), Canal("UCa", "Lopzin")]
    RepositorioListaSqlite(tmp_path / "sonda.db").salvar(canais)
    assert RepositorioListaSqlite(tmp_path / "sonda.db").carregar() == canais


def test_salvar_substitui_o_conteudo_anterior(tmp_path: Path) -> None:
    repositorio = RepositorioListaSqlite(tmp_path / "sonda.db")
    repositorio.salvar([Canal("UCa", "A"), Canal("UCb", "B")])
    repositorio.salvar([Canal("UCb", "B")])
    assert repositorio.carregar() == [Canal("UCb", "B")]


def test_salvar_lista_vazia_esvazia_o_banco(tmp_path: Path) -> None:
    repositorio = RepositorioListaSqlite(tmp_path / "sonda.db")
    repositorio.salvar([Canal("UCa", "A")])
    repositorio.salvar([])
    assert repositorio.carregar() == []


def test_cria_a_pasta_do_banco_se_nao_existir(tmp_path: Path) -> None:
    caminho = tmp_path / "dados" / "sonda.db"
    RepositorioListaSqlite(caminho).salvar([Canal("UCa", "A")])
    assert caminho.exists()
