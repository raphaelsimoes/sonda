from datetime import datetime
from pathlib import Path

from sonda.apresentacao.backup_na_tela import descrever_ultimo, fazer_backup_da_tela
from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.erros import ErroSonda

FEITO_EM = datetime(2026, 12, 6, 14, 10).astimezone()
INFO = InfoDoBackup(Path("C:/sonda/dados/backups/sonda_2026-12-06_1410.db"), FEITO_EM, 389_120)


class _Copiador:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro = erro

    def fazer(self, nome_base: str) -> InfoDoBackup:
        if self.erro:
            raise self.erro
        return INFO

    def ultimo(self) -> InfoDoBackup | None:
        return INFO


def test_sem_backup_diz_que_nenhum_foi_feito() -> None:
    assert descrever_ultimo(None) == "Nenhum backup ainda."


def test_ultimo_backup_mostra_data_hora_e_tamanho() -> None:
    assert descrever_ultimo(INFO) == "Último backup: 06/12/2026, 14:10 (380 KB)"


def test_backup_feito_mostra_o_caminho_e_a_pasta_para_abrir() -> None:
    resultado = fazer_backup_da_tela(_Copiador(), FEITO_EM)

    assert not resultado.erro
    assert resultado.mensagem == f"Backup salvo em: {INFO.caminho}"
    assert resultado.pasta == INFO.caminho.parent
    assert resultado.ultimo == INFO


def test_erro_vira_mensagem_sem_pasta() -> None:
    resultado = fazer_backup_da_tela(_Copiador(OSError(13, "Permissão negada")), FEITO_EM)

    assert resultado.erro and resultado.pasta is None and resultado.ultimo is None
    assert resultado.mensagem == "Não consegui fazer o backup: Permissão negada."


def test_erro_esperado_mantem_a_mensagem() -> None:
    resultado = fazer_backup_da_tela(_Copiador(ErroSonda("Ainda não há banco para copiar.")), FEITO_EM)

    assert resultado.erro and resultado.mensagem == "Ainda não há banco para copiar."
