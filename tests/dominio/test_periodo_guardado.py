from datetime import date, timedelta

from sonda.dominio.periodo_guardado import periodo_dos_dados

DIAS = {date(2026, 11, 25) + timedelta(days=i) for i in range(9)}  # 25/11 a 03/12


def test_termina_no_ultimo_dia_guardado() -> None:
    _, fim = periodo_dos_dados(DIAS, 28)

    assert fim == date(2026, 12, 3)


def test_historico_curto_comeca_no_primeiro_dia_guardado() -> None:
    inicio, _ = periodo_dos_dados(DIAS, 28)

    assert inicio == date(2026, 11, 25)


def test_historico_longo_respeita_os_dias_pedidos() -> None:
    inicio, fim = periodo_dos_dados(DIAS, 3)

    assert (inicio, fim) == (date(2026, 12, 1), date(2026, 12, 3))
