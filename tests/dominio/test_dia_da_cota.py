from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from sonda.dominio.dia_da_cota import dia_da_cota


def _utc(ano: int, mes: int, dia: int, hora: int, minuto: int = 0) -> datetime:
    return datetime(ano, mes, dia, hora, minuto, tzinfo=UTC)


def test_no_inverno_a_virada_e_as_8h_utc() -> None:
    # Horário padrão do Pacífico (UTC-8): meia-noite lá = 08:00 UTC.
    assert dia_da_cota(_utc(2026, 11, 29, 7, 59)) == date(2026, 11, 28)
    assert dia_da_cota(_utc(2026, 11, 29, 8, 0)) == date(2026, 11, 29)


def test_no_verao_a_virada_e_as_7h_utc() -> None:
    # Horário de verão do Pacífico (UTC-7): meia-noite lá = 07:00 UTC.
    assert dia_da_cota(_utc(2026, 7, 1, 6, 59)) == date(2026, 6, 30)
    assert dia_da_cota(_utc(2026, 7, 1, 7, 0)) == date(2026, 7, 1)


def test_meio_do_dia_em_brasilia_ainda_e_o_mesmo_dia() -> None:
    brasilia = timezone(timedelta(hours=-3))
    assert dia_da_cota(datetime(2026, 11, 29, 12, 0, tzinfo=brasilia)) == date(2026, 11, 29)


def test_madrugada_em_brasilia_ainda_conta_no_dia_anterior_do_pacifico() -> None:
    # 04:00 em Brasília (UTC-3) = 07:00 UTC = 23:00 do dia anterior no Pacífico (inverno).
    brasilia = timezone(timedelta(hours=-3))
    assert dia_da_cota(datetime(2026, 11, 29, 4, 0, tzinfo=brasilia)) == date(2026, 11, 28)


def test_a_mudanca_do_horario_de_verao_nao_embaralha_os_dias() -> None:
    # 08/03/2026: os EUA adiantam o relógio às 2h; o dia segue a regra de cada lado.
    assert dia_da_cota(_utc(2026, 3, 8, 7, 59)) == date(2026, 3, 7)
    assert dia_da_cota(_utc(2026, 3, 8, 8, 0)) == date(2026, 3, 8)
    assert dia_da_cota(_utc(2026, 3, 9, 6, 59)) == date(2026, 3, 8)
    assert dia_da_cota(_utc(2026, 3, 9, 7, 0)) == date(2026, 3, 9)


def test_data_sem_fuso_e_recusada() -> None:
    with pytest.raises(ValueError, match="fuso"):
        dia_da_cota(datetime(2026, 11, 29, 12, 0))
