from datetime import date
from pathlib import Path

from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.infraestrutura.retencao_sqlite import RepositorioRetencaoSqlite

INICIO, FIM = date(2026, 11, 6), date(2026, 12, 3)


def _curva(video_id: str = "abc", audiencia: float = 0.9) -> CurvaDeRetencao:
    return CurvaDeRetencao(
        video_id, [PontoDeRetencao(0.01, 1.0, 0.5), PontoDeRetencao(0.02, audiencia, None)]
    )


def test_nunca_baixada_devolve_none(tmp_path: Path) -> None:
    assert RepositorioRetencaoSqlite(tmp_path / "sonda.db").carregar("abc", INICIO, FIM) is None


def test_guarda_e_devolve_a_curva_inclusive_desempenho_relativo_ausente(tmp_path: Path) -> None:
    repositorio = RepositorioRetencaoSqlite(tmp_path / "sonda.db")

    repositorio.guardar(INICIO, FIM, _curva())

    assert repositorio.carregar("abc", INICIO, FIM) == _curva()


def test_baixar_de_novo_substitui_a_curva(tmp_path: Path) -> None:
    repositorio = RepositorioRetencaoSqlite(tmp_path / "sonda.db")
    repositorio.guardar(INICIO, FIM, _curva(audiencia=0.9))

    repositorio.guardar(INICIO, FIM, _curva(audiencia=0.7))

    assert repositorio.carregar("abc", INICIO, FIM) == _curva(audiencia=0.7)


def test_curva_vazia_guardada_nao_e_none(tmp_path: Path) -> None:
    repositorio = RepositorioRetencaoSqlite(tmp_path / "sonda.db")

    repositorio.guardar(INICIO, FIM, CurvaDeRetencao("abc", []))

    assert repositorio.carregar("abc", INICIO, FIM) == CurvaDeRetencao("abc", [])


def test_videos_e_periodos_diferentes_nao_se_misturam(tmp_path: Path) -> None:
    repositorio = RepositorioRetencaoSqlite(tmp_path / "sonda.db")
    repositorio.guardar(INICIO, FIM, _curva("abc"))
    repositorio.guardar(INICIO, FIM, _curva("def", 0.1))
    repositorio.guardar(date(2026, 11, 27), FIM, _curva("abc", 0.3))

    assert repositorio.carregar("abc", INICIO, FIM) == _curva("abc")
    assert repositorio.carregar("def", INICIO, FIM) == _curva("def", 0.1)
    assert repositorio.carregar("abc", date(2026, 11, 27), FIM) == _curva("abc", 0.3)
