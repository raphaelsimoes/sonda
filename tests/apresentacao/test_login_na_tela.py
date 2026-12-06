from datetime import date

from sonda.apresentacao.login_na_tela import texto_da_faixa_do_login
from sonda.dominio.validade_do_login import SituacaoDoLogin, StatusDoLogin


def test_vence_em_breve_conta_os_dias_no_singular_e_no_plural() -> None:
    um = StatusDoLogin(SituacaoDoLogin.VENCE_EM_BREVE, 1, date(2026, 12, 7))
    dois = StatusDoLogin(SituacaoDoLogin.VENCE_EM_BREVE, 2, date(2026, 12, 8))

    assert texto_da_faixa_do_login(um) == "Seu login deve vencer em 1 dia."
    assert texto_da_faixa_do_login(dois) == "Seu login deve vencer em 2 dias."


def test_vencido_pelo_calculo_diz_que_deve_ter_vencido() -> None:
    assert texto_da_faixa_do_login(StatusDoLogin(SituacaoDoLogin.VENCIDO)) == "Seu login deve ter vencido."


def test_sem_aviso_e_desconhecido_nao_tem_faixa() -> None:
    assert texto_da_faixa_do_login(StatusDoLogin(SituacaoDoLogin.SEM_AVISO, None, date(2026, 12, 10))) is None
    assert texto_da_faixa_do_login(StatusDoLogin(SituacaoDoLogin.DESCONHECIDO)) is None
