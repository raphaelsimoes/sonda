import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.infraestrutura.desempenho_sqlite import RepositorioDesempenhoSqlite

INICIO = date(2026, 11, 6)
FIM = date(2026, 12, 3)


def _video(video_id: str, views: int = 10) -> DesempenhoVideo:
    return DesempenhoVideo(video_id, views, 20, 61.5, 43.25, 2)


def test_periodo_nunca_baixado_devolve_none(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")

    assert repositorio.carregar(INICIO, FIM) is None


def test_guarda_e_devolve_os_videos_do_periodo(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")
    videos = [_video("a", 50), _video("b", 5)]

    repositorio.guardar(INICIO, FIM, videos)

    assert sorted(repositorio.carregar(INICIO, FIM) or [], key=lambda v: v.video_id) == videos


def test_guarda_e_devolve_o_tipo_do_video(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")
    short = DesempenhoVideo("s", 9, 1, 15.0, 90.0, 0, tipo="SHORTS")

    repositorio.guardar(INICIO, FIM, [short, _video("a")])

    carregado = {v.video_id: v for v in repositorio.carregar(INICIO, FIM) or []}
    assert carregado["s"].tipo == "SHORTS"
    assert carregado["a"].tipo is None


def test_banco_antigo_sem_a_coluna_de_tipo_e_migrado_sem_perder_dados(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    with closing(sqlite3.connect(caminho)) as conexao, conexao:
        conexao.execute("CREATE TABLE desempenho_periodo_baixado (inicio TEXT, fim TEXT, PRIMARY KEY (inicio, fim))")
        conexao.execute(
            "CREATE TABLE desempenho_video_periodo (inicio TEXT NOT NULL, fim TEXT NOT NULL, "
            "video_id TEXT NOT NULL, views INTEGER NOT NULL, minutos_assistidos INTEGER NOT NULL, "
            "duracao_media REAL NOT NULL, percentual_medio REAL NOT NULL, "
            "inscritos_ganhos INTEGER NOT NULL, PRIMARY KEY (inicio, fim, video_id))"
        )
        conexao.execute("INSERT INTO desempenho_periodo_baixado VALUES (?, ?)", (INICIO.isoformat(), FIM.isoformat()))
        conexao.execute(
            "INSERT INTO desempenho_video_periodo VALUES (?, ?, 'a', 10, 20, 61.5, 43.25, 2)",
            (INICIO.isoformat(), FIM.isoformat()),
        )

    repositorio = RepositorioDesempenhoSqlite(caminho)

    assert repositorio.carregar(INICIO, FIM) == [_video("a")]  # tipo desconhecido, dados intactos
    repositorio.guardar(INICIO, FIM, [DesempenhoVideo("a", 10, 20, 61.5, 43.25, 2, tipo="SHORTS")])
    assert (repositorio.carregar(INICIO, FIM) or [])[0].tipo == "SHORTS"


def test_periodo_baixado_sem_nenhum_video_devolve_lista_vazia_e_nao_none(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")

    repositorio.guardar(INICIO, FIM, [])

    assert repositorio.carregar(INICIO, FIM) == []


def test_baixar_de_novo_o_mesmo_periodo_substitui_os_videos(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")
    repositorio.guardar(INICIO, FIM, [_video("a"), _video("b")])

    repositorio.guardar(INICIO, FIM, [_video("a", 99)])

    assert repositorio.carregar(INICIO, FIM) == [_video("a", 99)]


def test_periodos_diferentes_nao_se_misturam(tmp_path: Path) -> None:
    repositorio = RepositorioDesempenhoSqlite(tmp_path / "sonda.db")
    outro_inicio = date(2026, 11, 27)
    repositorio.guardar(INICIO, FIM, [_video("a")])
    repositorio.guardar(outro_inicio, FIM, [_video("b")])

    assert repositorio.carregar(INICIO, FIM) == [_video("a")]
    assert repositorio.carregar(outro_inicio, FIM) == [_video("b")]
