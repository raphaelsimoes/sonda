import os
import sqlite3
from pathlib import Path

import pytest

from sonda.dominio.erros import ErroSonda
from sonda.infraestrutura.backup_sqlite import BackupDoBancoSqlite


def _banco(caminho: Path) -> Path:
    with sqlite3.connect(caminho) as conexao:
        conexao.execute("CREATE TABLE palavras (termo TEXT)")
        conexao.execute("INSERT INTO palavras VALUES ('horror cósmico')")
    conexao.close()
    return caminho


def _termos(caminho: Path) -> list[tuple]:
    with sqlite3.connect(caminho) as conexao:
        linhas = conexao.execute("SELECT termo FROM palavras").fetchall()
    conexao.close()
    return linhas


def test_copia_o_banco_para_a_pasta_criando_a_pasta(tmp_path: Path) -> None:
    banco, pasta = _banco(tmp_path / "sonda.db"), tmp_path / "dados" / "backups"

    info = BackupDoBancoSqlite(banco, pasta).fazer("sonda_2026-12-06_1410")

    assert info.caminho == pasta / "sonda_2026-12-06_1410.db"
    assert _termos(info.caminho) == [("horror cósmico",)]
    assert info.tamanho == info.caminho.stat().st_size > 0


def test_copia_consistente_mesmo_com_o_banco_aberto(tmp_path: Path) -> None:
    banco = _banco(tmp_path / "sonda.db")
    aberta = sqlite3.connect(banco)
    aberta.execute("INSERT INTO palavras VALUES ('cthulhu')")
    aberta.commit()
    try:
        info = BackupDoBancoSqlite(banco, tmp_path / "b").fazer("sonda_x")
    finally:
        aberta.close()

    assert sorted(_termos(info.caminho)) == [("cthulhu",), ("horror cósmico",)]


def test_nunca_sobrescreve_um_backup_do_mesmo_minuto(tmp_path: Path) -> None:
    banco, pasta = _banco(tmp_path / "sonda.db"), tmp_path / "b"
    repositorio = BackupDoBancoSqlite(banco, pasta)

    nomes = [repositorio.fazer("sonda_2026-12-06_1410").caminho.name for _ in range(3)]

    assert nomes == ["sonda_2026-12-06_1410.db", "sonda_2026-12-06_1410_2.db", "sonda_2026-12-06_1410_3.db"]


def test_nao_cria_banco_vazio_quando_nao_ha_banco(tmp_path: Path) -> None:
    with pytest.raises(ErroSonda, match="Ainda não há banco"):
        BackupDoBancoSqlite(tmp_path / "sonda.db", tmp_path / "b").fazer("sonda_x")

    assert not (tmp_path / "sonda.db").exists()


def test_sem_pasta_ou_sem_backups_nao_ha_ultimo(tmp_path: Path) -> None:
    repositorio = BackupDoBancoSqlite(_banco(tmp_path / "sonda.db"), tmp_path / "b")
    assert repositorio.ultimo() is None

    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "anotacao.txt").write_text("não é backup")
    assert repositorio.ultimo() is None


def test_o_ultimo_e_o_mais_recente_so_entre_os_arquivos_db(tmp_path: Path) -> None:
    repositorio = BackupDoBancoSqlite(_banco(tmp_path / "sonda.db"), tmp_path / "b")
    antigo = repositorio.fazer("sonda_a").caminho
    novo = repositorio.fazer("sonda_b").caminho
    os.utime(antigo, (1_000_000_000, 1_000_000_000))
    os.utime(novo, (1_800_000_000, 1_800_000_000))
    (tmp_path / "b" / "mais_novo.txt").write_text("x")

    info = repositorio.ultimo()

    assert info is not None and info.caminho == novo
    assert info.feito_em.timestamp() == 1_800_000_000
