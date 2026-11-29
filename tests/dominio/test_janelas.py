from datetime import UTC, date, datetime

import pytest

from sonda.dominio.janelas import Janela, gerar_janelas, janelas_recentes


def _dia(ano: int, mes: int, dia: int) -> datetime:
    return datetime(ano, mes, dia, tzinfo=UTC)


def test_um_ano_em_trimestres_da_quatro_janelas_contiguas() -> None:
    janelas = gerar_janelas(date(2025, 1, 1), date(2026, 1, 1))
    assert janelas == [
        Janela(_dia(2025, 1, 1), _dia(2025, 4, 1)),
        Janela(_dia(2025, 4, 1), _dia(2025, 7, 1)),
        Janela(_dia(2025, 7, 1), _dia(2025, 10, 1)),
        Janela(_dia(2025, 10, 1), _dia(2026, 1, 1)),
    ]


def test_o_tamanho_da_janela_em_meses_e_ajustavel() -> None:
    janelas = gerar_janelas(date(2025, 1, 1), date(2025, 7, 1), meses=2)
    assert [(j.inicio.month, j.fim.month) for j in janelas] == [(1, 3), (3, 5), (5, 7)]


def test_a_ultima_janela_e_cortada_no_fim_do_periodo() -> None:
    janelas = gerar_janelas(date(2025, 1, 1), date(2025, 11, 1))
    assert janelas[-1] == Janela(_dia(2025, 10, 1), _dia(2025, 11, 1))
    assert len(janelas) == 4


def test_periodo_menor_que_uma_janela_vira_uma_janela_so() -> None:
    assert gerar_janelas(date(2025, 1, 10), date(2025, 2, 1)) == [
        Janela(_dia(2025, 1, 10), _dia(2025, 2, 1))
    ]


def test_no_fim_do_mes_o_dia_se_ajusta_ao_tamanho_do_mes() -> None:
    # 31/01 + 1 mês cai em 28/02 (2025 não é bissexto), e a seguinte parte de 31/01 + 2 meses.
    janelas = gerar_janelas(date(2025, 1, 31), date(2025, 4, 30), meses=1)
    assert [j.fim.date() for j in janelas] == [date(2025, 2, 28), date(2025, 3, 31), date(2025, 4, 30)]


def test_as_janelas_nao_se_sobrepoem_nem_deixam_buracos() -> None:
    janelas = gerar_janelas(date(2024, 3, 15), date(2026, 11, 29), meses=3)
    assert janelas[0].inicio == _dia(2024, 3, 15)
    assert janelas[-1].fim == _dia(2026, 11, 29)
    assert all(a.fim == b.inicio for a, b in zip(janelas, janelas[1:], strict=False))


def test_periodo_vazio_nao_gera_janelas() -> None:
    assert gerar_janelas(date(2025, 1, 1), date(2025, 1, 1)) == []


def test_fim_antes_do_inicio_e_erro() -> None:
    with pytest.raises(ValueError, match="fim"):
        gerar_janelas(date(2025, 6, 1), date(2025, 1, 1))


@pytest.mark.parametrize("meses", [0, -3])
def test_janela_precisa_ter_ao_menos_um_mes(meses: int) -> None:
    with pytest.raises(ValueError, match="mês"):
        gerar_janelas(date(2025, 1, 1), date(2026, 1, 1), meses=meses)


def test_ultimos_24_meses_em_trimestres_sao_8_janelas_ate_hoje() -> None:
    janelas = janelas_recentes(date(2026, 11, 29), ultimos_meses=24)
    assert len(janelas) == 8
    assert janelas[0].inicio == _dia(2024, 11, 29)
    assert janelas[-1].fim == _dia(2026, 11, 29)


def test_ultimos_meses_com_janela_de_um_mes() -> None:
    assert len(janelas_recentes(date(2026, 11, 29), ultimos_meses=6, janela_meses=1)) == 6


def test_ultimos_meses_menor_que_a_janela_vira_uma_janela_so() -> None:
    janelas = janelas_recentes(date(2026, 11, 29), ultimos_meses=1)
    assert janelas == [Janela(_dia(2026, 10, 29), _dia(2026, 11, 29))]


def test_ultimos_meses_precisa_ser_ao_menos_um() -> None:
    with pytest.raises(ValueError, match="mês"):
        janelas_recentes(date(2026, 11, 29), ultimos_meses=0)
