import pytest

from sonda.dominio.formatacao import duracao_mmss, milhares, percentual, porcentagem


def test_milhares_usa_ponto() -> None:
    assert milhares(4123) == "4.123"
    assert milhares(1234567) == "1.234.567"
    assert milhares(7) == "7"


def test_porcentagem_de_fracao_usa_virgula() -> None:
    assert porcentagem(0.0213) == "2,1%"
    assert porcentagem(0.0) == "0,0%"


@pytest.mark.parametrize(("segundos", "esperado"), [(125, "2:05"), (785.4, "13:05"), (9, "0:09")])
def test_duracao_em_minutos_e_segundos(segundos: float, esperado: str) -> None:
    assert duracao_mmss(segundos) == esperado


def test_percentual_de_0_a_100_sem_casas() -> None:
    assert percentual(43.4) == "43%"
    assert percentual(25.6) == "26%"


def test_tamanho_de_arquivo_em_portugues() -> None:
    from sonda.dominio.formatacao import tamanho_de_arquivo

    assert tamanho_de_arquivo(0) == "0 B"
    assert tamanho_de_arquivo(900) == "900 B"
    assert tamanho_de_arquivo(389_120) == "380 KB"
    assert tamanho_de_arquivo(1_572_864) == "1,5 MB"
    assert tamanho_de_arquivo(3 * 1024 * 1024) == "3 MB"
