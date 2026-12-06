import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from sonda.aplicacao.fazer_backup import fazer_backup, ultimo_backup
from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.erros import ErroSonda

AGORA = datetime(2026, 12, 6, 17, 10, tzinfo=UTC)


class _CopiadorFalso:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro, self.pedidos = erro, []
        self.guardado = InfoDoBackup(Path("b/sonda_antigo.db"), AGORA, 1000)

    def fazer(self, nome_base: str) -> InfoDoBackup:
        self.pedidos.append(nome_base)
        if self.erro:
            raise self.erro
        return InfoDoBackup(Path(f"b/{nome_base}.db"), AGORA, 2048)

    def ultimo(self) -> InfoDoBackup | None:
        return self.guardado


def test_o_nome_leva_a_data_e_a_hora_do_dia_no_horario_local() -> None:
    copiador = _CopiadorFalso()

    info = fazer_backup(copiador, AGORA)

    esperado = AGORA.astimezone().strftime("sonda_%Y-%m-%d_%H%M")
    assert copiador.pedidos == [esperado]
    assert info.caminho == Path(f"b/{esperado}.db")


def test_falha_de_disco_vira_mensagem_em_portugues() -> None:
    erro = OSError(28, "No space left on device")
    with pytest.raises(ErroSonda, match="Não consegui fazer o backup: No space left on device"):
        fazer_backup(_CopiadorFalso(erro), AGORA)


def test_falha_do_sqlite_tambem_vira_mensagem_em_portugues() -> None:
    with pytest.raises(ErroSonda, match="Não consegui fazer o backup"):
        fazer_backup(_CopiadorFalso(sqlite3.OperationalError("database is locked")), AGORA)


def test_erro_esperado_passa_como_esta() -> None:
    with pytest.raises(ErroSonda, match="Ainda não há banco"):
        fazer_backup(_CopiadorFalso(ErroSonda("Ainda não há banco")), AGORA)


def test_o_ultimo_backup_vem_do_copiador() -> None:
    assert ultimo_backup(_CopiadorFalso()).tamanho == 1000
