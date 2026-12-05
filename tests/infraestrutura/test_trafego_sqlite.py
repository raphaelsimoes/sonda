from datetime import date
from pathlib import Path

from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.infraestrutura.trafego_sqlite import RepositorioTrafegoSqlite

INICIO, FIM = date(2026, 11, 6), date(2026, 12, 3)


def _trafego(video_id: str = "abc", views: int = 50) -> TrafegoDoVideo:
    return TrafegoDoVideo(
        video_id, [FonteDeTrafego("YT_SEARCH", views, 120), FonteDeTrafego("EXT_URL", 5, 3)]
    )


def test_nunca_baixado_devolve_none(tmp_path: Path) -> None:
    assert RepositorioTrafegoSqlite(tmp_path / "sonda.db").carregar("abc", INICIO, FIM) is None


def test_guarda_e_devolve_as_fontes_das_mais_vistas_para_as_menos(tmp_path: Path) -> None:
    repositorio = RepositorioTrafegoSqlite(tmp_path / "sonda.db")

    repositorio.guardar(INICIO, FIM, _trafego())

    assert repositorio.carregar("abc", INICIO, FIM) == _trafego()


def test_baixar_de_novo_substitui(tmp_path: Path) -> None:
    repositorio = RepositorioTrafegoSqlite(tmp_path / "sonda.db")
    repositorio.guardar(INICIO, FIM, _trafego(views=50))

    repositorio.guardar(INICIO, FIM, _trafego(views=70))

    assert repositorio.carregar("abc", INICIO, FIM) == _trafego(views=70)


def test_baixado_sem_fontes_nao_e_none(tmp_path: Path) -> None:
    repositorio = RepositorioTrafegoSqlite(tmp_path / "sonda.db")

    repositorio.guardar(INICIO, FIM, TrafegoDoVideo("abc", []))

    assert repositorio.carregar("abc", INICIO, FIM) == TrafegoDoVideo("abc", [])


def test_videos_e_periodos_diferentes_nao_se_misturam(tmp_path: Path) -> None:
    repositorio = RepositorioTrafegoSqlite(tmp_path / "sonda.db")
    repositorio.guardar(INICIO, FIM, _trafego("abc", 50))
    repositorio.guardar(INICIO, FIM, _trafego("def", 9))
    repositorio.guardar(date(2026, 11, 27), FIM, _trafego("abc", 7))

    assert repositorio.carregar("abc", INICIO, FIM) == _trafego("abc", 50)
    assert repositorio.carregar("def", INICIO, FIM) == _trafego("def", 9)
    assert repositorio.carregar("abc", date(2026, 11, 27), FIM) == _trafego("abc", 7)
