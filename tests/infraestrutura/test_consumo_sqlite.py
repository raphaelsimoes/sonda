from datetime import date
from pathlib import Path

from sonda.dominio.modelos import Canal
from sonda.infraestrutura.consumo_sqlite import RegistroConsumoSqlite
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite

DIA_28 = date(2026, 11, 28)
DIA_29 = date(2026, 11, 29)


def test_dia_sem_registro_tem_zero_buscas(tmp_path: Path) -> None:
    assert RegistroConsumoSqlite(tmp_path / "sonda.db").buscas_do_dia(DIA_29) == 0


def test_soma_as_buscas_do_mesmo_dia(tmp_path: Path) -> None:
    registro = RegistroConsumoSqlite(tmp_path / "sonda.db")
    registro.somar_buscas(DIA_29, 1)
    registro.somar_buscas(DIA_29, 4)
    assert registro.buscas_do_dia(DIA_29) == 5


def test_cada_dia_tem_a_sua_contagem(tmp_path: Path) -> None:
    registro = RegistroConsumoSqlite(tmp_path / "sonda.db")
    registro.somar_buscas(DIA_28, 7)
    registro.somar_buscas(DIA_29, 2)
    assert (registro.buscas_do_dia(DIA_28), registro.buscas_do_dia(DIA_29)) == (7, 2)


def test_a_contagem_sobrevive_a_uma_nova_execucao(tmp_path: Path) -> None:
    RegistroConsumoSqlite(tmp_path / "sonda.db").somar_buscas(DIA_29, 3)
    assert RegistroConsumoSqlite(tmp_path / "sonda.db").buscas_do_dia(DIA_29) == 3


def test_divide_o_arquivo_com_a_lista(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    RepositorioListaSqlite(caminho).salvar([Canal("UCl", "Na lista")])
    RegistroConsumoSqlite(caminho).somar_buscas(DIA_29, 2)
    assert RepositorioListaSqlite(caminho).carregar() == [Canal("UCl", "Na lista")]
    assert RegistroConsumoSqlite(caminho).buscas_do_dia(DIA_29) == 2
