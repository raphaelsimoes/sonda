from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.dominio.palavras import Idioma, Palavra
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite
from sonda.infraestrutura.palavras_sqlite import RepositorioPalavrasSqlite


def test_banco_novo_nao_tem_palavras(tmp_path: Path) -> None:
    assert RepositorioPalavrasSqlite(tmp_path / "sonda.db").carregar() == []


def test_salva_e_carrega_na_ordem_com_acentos_e_idioma(tmp_path: Path) -> None:
    palavras = [
        Palavra("horror cósmico", Idioma.PT),
        Palavra("cosmic horror", Idioma.EN),
        Palavra("cthulhu", Idioma.PT),
        Palavra("cthulhu", Idioma.EN),
    ]
    RepositorioPalavrasSqlite(tmp_path / "sonda.db").salvar(palavras)
    assert RepositorioPalavrasSqlite(tmp_path / "sonda.db").carregar() == palavras


def test_salvar_substitui_o_conteudo_anterior(tmp_path: Path) -> None:
    repositorio = RepositorioPalavrasSqlite(tmp_path / "sonda.db")
    repositorio.salvar([Palavra("a", Idioma.PT), Palavra("b", Idioma.PT)])
    repositorio.salvar([Palavra("b", Idioma.PT)])
    assert repositorio.carregar() == [Palavra("b", Idioma.PT)]


def test_divide_o_arquivo_com_a_lista(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    RepositorioListaSqlite(caminho).salvar([Canal("UCl", "Na lista")])
    RepositorioPalavrasSqlite(caminho).salvar([Palavra("lovecraft", Idioma.PT)])
    assert RepositorioListaSqlite(caminho).carregar() == [Canal("UCl", "Na lista")]
    assert RepositorioPalavrasSqlite(caminho).carregar() == [Palavra("lovecraft", Idioma.PT)]
