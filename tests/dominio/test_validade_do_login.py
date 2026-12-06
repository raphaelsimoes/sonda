from datetime import UTC, date, datetime, timedelta

from sonda.dominio.validade_do_login import (
    DIAS_DE_AVISO,
    VALIDADE_DO_LOGIN_EM_DIAS,
    SituacaoDoLogin,
    situacao_do_login,
)

FEITO_EM = datetime(2026, 12, 3, 14, 0, tzinfo=UTC)


def _depois(**tempo) -> datetime:
    return FEITO_EM + timedelta(**tempo)


def test_a_validade_e_de_sete_dias_e_o_aviso_comeca_com_dois() -> None:
    assert VALIDADE_DO_LOGIN_EM_DIAS == 7
    assert DIAS_DE_AVISO == 2


def test_sem_data_do_login_a_situacao_e_desconhecida_e_sem_aviso() -> None:
    status = situacao_do_login(None, FEITO_EM)

    assert status.situacao is SituacaoDoLogin.DESCONHECIDO
    assert status.dias_restantes is None and status.vence_por_volta_de is None


def test_com_mais_de_dois_dias_sobrando_nao_avisa_e_diz_por_volta_de_que_dia() -> None:
    status = situacao_do_login(FEITO_EM, _depois(days=3, hours=1))  # sobram 3 dias e 23 h

    assert status.situacao is SituacaoDoLogin.SEM_AVISO
    assert status.vence_por_volta_de == date(2026, 12, 10)


def test_com_dois_dias_ou_menos_avisa_contando_dia_cheio_para_cima() -> None:
    dois = situacao_do_login(FEITO_EM, _depois(days=5))  # sobram exatamente 2 dias
    quase_dois = situacao_do_login(FEITO_EM, _depois(days=5, hours=3))  # 1 dia e 21 h
    um = situacao_do_login(FEITO_EM, _depois(days=6, hours=2))  # 22 h
    ultima_hora = situacao_do_login(FEITO_EM, _depois(days=6, hours=23))

    assert (dois.situacao, dois.dias_restantes) == (SituacaoDoLogin.VENCE_EM_BREVE, 2)
    assert (quase_dois.situacao, quase_dois.dias_restantes) == (SituacaoDoLogin.VENCE_EM_BREVE, 2)
    assert (um.situacao, um.dias_restantes) == (SituacaoDoLogin.VENCE_EM_BREVE, 1)
    assert (ultima_hora.situacao, ultima_hora.dias_restantes) == (SituacaoDoLogin.VENCE_EM_BREVE, 1)


def test_passados_os_sete_dias_o_login_deve_ter_vencido() -> None:
    no_limite = situacao_do_login(FEITO_EM, _depois(days=7))
    muito_depois = situacao_do_login(FEITO_EM, _depois(days=30))

    assert no_limite.situacao is SituacaoDoLogin.VENCIDO
    assert muito_depois.situacao is SituacaoDoLogin.VENCIDO
    assert no_limite.dias_restantes is None
