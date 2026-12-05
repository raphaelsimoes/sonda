from datetime import date
from pathlib import Path

from sonda.dominio.alcance import AlcanceDiario
from sonda.infraestrutura.alcance_sqlite import RepositorioAlcanceSqlite
from sonda.infraestrutura.consumo_sqlite import RegistroConsumoSqlite

DIA_2 = date(2026, 12, 2)
DIA_3 = date(2026, 12, 3)


def _linha(dia: date, video: str, impressoes: int = 10, ctr: float = 0.0) -> AlcanceDiario:
    return AlcanceDiario(dia, video, impressoes, ctr)


def test_banco_novo_nao_tem_dias_nem_linhas(tmp_path: Path) -> None:
    repositorio = RepositorioAlcanceSqlite(tmp_path / "sonda.db")

    assert repositorio.dias_baixados() == set()
    assert repositorio.carregar() == []


def test_guarda_as_linhas_do_dia_e_marca_o_dia_como_baixado(tmp_path: Path) -> None:
    repositorio = RepositorioAlcanceSqlite(tmp_path / "sonda.db")
    linhas = [_linha(DIA_3, "a", 19, 0.0), _linha(DIA_3, "b", 26, 0.0385)]

    repositorio.guardar_dia(DIA_3, linhas)

    assert repositorio.dias_baixados() == {DIA_3}
    assert sorted(repositorio.carregar(), key=lambda l: l.video_id) == linhas


def test_dia_sem_nenhuma_linha_tambem_conta_como_baixado(tmp_path: Path) -> None:
    repositorio = RepositorioAlcanceSqlite(tmp_path / "sonda.db")

    repositorio.guardar_dia(DIA_2, [])

    assert repositorio.dias_baixados() == {DIA_2}
    assert repositorio.carregar() == []


def test_guardar_o_mesmo_dia_de_novo_substitui_sem_duplicar(tmp_path: Path) -> None:
    repositorio = RepositorioAlcanceSqlite(tmp_path / "sonda.db")
    repositorio.guardar_dia(DIA_3, [_linha(DIA_3, "a", 10), _linha(DIA_3, "b", 20)])

    repositorio.guardar_dia(DIA_3, [_linha(DIA_3, "a", 12)])

    assert repositorio.carregar() == [_linha(DIA_3, "a", 12)]


def test_os_dias_ficam_separados(tmp_path: Path) -> None:
    repositorio = RepositorioAlcanceSqlite(tmp_path / "sonda.db")
    repositorio.guardar_dia(DIA_2, [_linha(DIA_2, "a")])
    repositorio.guardar_dia(DIA_3, [_linha(DIA_3, "a")])

    assert repositorio.dias_baixados() == {DIA_2, DIA_3}
    assert len(repositorio.carregar()) == 2


def test_sobrevive_a_uma_nova_execucao_e_divide_o_arquivo_com_a_cota(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    RepositorioAlcanceSqlite(caminho).guardar_dia(DIA_3, [_linha(DIA_3, "a")])
    RegistroConsumoSqlite(caminho).somar_buscas(DIA_3, 2)

    assert RepositorioAlcanceSqlite(caminho).dias_baixados() == {DIA_3}
    assert RegistroConsumoSqlite(caminho).buscas_do_dia(DIA_3) == 2
