from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.ajustes_sqlite import RepositorioAjustesSqlite
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite


def test_ajuste_nunca_gravado_nao_existe(tmp_path: Path) -> None:
    assert RepositorioAjustesSqlite(tmp_path / "sonda.db").ler("poucos_dados") is None


def test_grava_e_le_o_ajuste(tmp_path: Path) -> None:
    ajustes = RepositorioAjustesSqlite(tmp_path / "sonda.db")

    ajustes.gravar("poucos_dados", "250")

    assert ajustes.ler("poucos_dados") == "250"


def test_gravar_de_novo_substitui_o_valor(tmp_path: Path) -> None:
    ajustes = RepositorioAjustesSqlite(tmp_path / "sonda.db")
    ajustes.gravar("poucos_dados", "250")

    ajustes.gravar("poucos_dados", "300")

    assert ajustes.ler("poucos_dados") == "300"


def test_apagar_volta_a_nao_ter_o_ajuste(tmp_path: Path) -> None:
    ajustes = RepositorioAjustesSqlite(tmp_path / "sonda.db")
    ajustes.gravar("poucos_dados", "250")

    ajustes.apagar("poucos_dados")

    assert ajustes.ler("poucos_dados") is None


def test_apagar_o_que_nao_existe_nao_da_erro(tmp_path: Path) -> None:
    RepositorioAjustesSqlite(tmp_path / "sonda.db").apagar("poucos_dados")


def test_o_ajuste_sobrevive_a_uma_nova_execucao(tmp_path: Path) -> None:
    RepositorioAjustesSqlite(tmp_path / "sonda.db").gravar("poucos_dados", "250")

    assert RepositorioAjustesSqlite(tmp_path / "sonda.db").ler("poucos_dados") == "250"


def test_divide_o_arquivo_com_a_lista(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    RepositorioListaSqlite(caminho).salvar([Canal("UCl", "Na lista")])
    RepositorioAjustesSqlite(caminho).gravar("poucos_dados", "250")

    assert RepositorioListaSqlite(caminho).carregar() == [Canal("UCl", "Na lista")]
    assert RepositorioAjustesSqlite(caminho).ler("poucos_dados") == "250"
