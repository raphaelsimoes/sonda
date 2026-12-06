import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sonda.dominio.modelos import Canal, Outlier, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.relatorio import RelatorioOutliers
from sonda.dominio.tipo_video import TipoVideo
from sonda.infraestrutura.leitura_outliers_sqlite import RepositorioLeituraOutliersSqlite

LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=30, videos_minimos_canal=5, vizinhos=10)
LIDA_EM = datetime(2026, 12, 6, 14, 2, tzinfo=UTC)


def _outlier(id_: str, razao: float, duracao: timedelta | None = timedelta(minutes=12)) -> Outlier:
    video = Video(
        id_, "UC1", 12345, datetime(2026, 3, 5, 10, 0, tzinfo=UTC), TipoVideo.LONGO,
        f"Título de {id_}: o horror cósmico", "Canal Um", duracao,
    )
    return Outlier(video, razao)


def _leitura(*outliers: Outlier) -> RelatorioOutliers:
    return RelatorioOutliers(LIDA_EM, LIMIARES, [Canal("UC1", "Canal Um"), Canal("UC2", "Canal Dois")], list(outliers))


def test_banco_novo_nao_tem_leitura(tmp_path: Path) -> None:
    assert RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db").carregar() is None


def test_salva_e_carrega_a_leitura_inteira(tmp_path: Path) -> None:
    leitura = _leitura(_outlier("a", 6.5), _outlier("b", 3.2, duracao=None))
    RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db").salvar(leitura)

    assert RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db").carregar() == leitura


def test_leitura_sem_outliers_tambem_fica_guardada(tmp_path: Path) -> None:
    repositorio = RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db")
    repositorio.salvar(_leitura())

    assert repositorio.carregar() == _leitura()


def test_a_nova_leitura_substitui_a_anterior(tmp_path: Path) -> None:
    repositorio = RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db")
    repositorio.salvar(_leitura(_outlier("a", 6.5), _outlier("b", 3.2)))
    repositorio.salvar(_leitura(_outlier("c", 4.0)))

    assert repositorio.carregar() == _leitura(_outlier("c", 4.0))


def test_a_ordem_dos_outliers_e_mantida(tmp_path: Path) -> None:
    leitura = _leitura(_outlier("z", 9.0), _outlier("a", 5.0), _outlier("m", 3.1))
    repositorio = RepositorioLeituraOutliersSqlite(tmp_path / "sonda.db")
    repositorio.salvar(leitura)

    assert [o.video.id for o in repositorio.carregar().outliers] == ["z", "a", "m"]


def test_so_cria_tabelas_novas_e_nao_mexe_nas_outras(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    with sqlite3.connect(caminho) as conexao:
        conexao.execute("CREATE TABLE palavras (termo TEXT)")
        conexao.execute("INSERT INTO palavras VALUES ('lovecraft')")
    RepositorioLeituraOutliersSqlite(caminho).salvar(_leitura(_outlier("a", 6.5)))

    with sqlite3.connect(caminho) as conexao:
        assert conexao.execute("SELECT termo FROM palavras").fetchall() == [("lovecraft",)]
