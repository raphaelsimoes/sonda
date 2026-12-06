from datetime import UTC, datetime, timedelta

from sonda.aplicacao.validade_do_login import CHAVE_LOGIN_FEITO_EM, consultar_status_do_login, registrar_login
from sonda.dominio.validade_do_login import SituacaoDoLogin

AGORA = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


class _Ajustes:
    def __init__(self) -> None:
        self.valores: dict[str, str] = {}

    def ler(self, chave: str) -> str | None:
        return self.valores.get(chave)

    def gravar(self, chave: str, valor: str) -> None:
        self.valores[chave] = valor

    def apagar(self, chave: str) -> None:
        self.valores.pop(chave, None)


def test_registrar_o_login_grava_a_data_e_a_hora_nos_ajustes() -> None:
    ajustes = _Ajustes()

    registrar_login(ajustes, AGORA)

    assert datetime.fromisoformat(ajustes.valores[CHAVE_LOGIN_FEITO_EM]) == AGORA


def test_o_registro_nos_ajustes_vale_mais_que_a_data_do_arquivo() -> None:
    ajustes = _Ajustes()
    registrar_login(ajustes, AGORA - timedelta(days=6, hours=5))  # 19 h de sobra: avisa

    status = consultar_status_do_login(ajustes, AGORA - timedelta(days=1), AGORA)  # arquivo diria "sem aviso"

    assert status.situacao is SituacaoDoLogin.VENCE_EM_BREVE and status.dias_restantes == 1


def test_sem_registro_usa_a_data_de_modificacao_do_arquivo_do_token() -> None:
    status = consultar_status_do_login(_Ajustes(), AGORA - timedelta(days=3), AGORA)

    assert status.situacao is SituacaoDoLogin.SEM_AVISO and status.vence_por_volta_de is not None


def test_sem_registro_nem_arquivo_a_situacao_e_desconhecida() -> None:
    assert consultar_status_do_login(_Ajustes(), None, AGORA).situacao is SituacaoDoLogin.DESCONHECIDO


def test_registro_estragado_cai_na_data_do_arquivo() -> None:
    ajustes = _Ajustes()
    ajustes.valores[CHAVE_LOGIN_FEITO_EM] = "ontem de tarde"

    status = consultar_status_do_login(ajustes, AGORA - timedelta(days=8), AGORA)

    assert status.situacao is SituacaoDoLogin.VENCIDO
