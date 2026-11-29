import pytest

from sonda.dominio.outliers import razao_outlier


def test_razao_e_views_dividido_pela_mediana_dos_outros() -> None:
    assert razao_outlier(3000, [1000, 1000, 1000]) == 3.0


def test_mediana_com_quantidade_par_usa_media_dos_dois_centrais() -> None:
    assert razao_outlier(600, [100, 300]) == 3.0


def test_mediana_ignora_extremos() -> None:
    assert razao_outlier(500, [100, 500, 1_000_000]) == 1.0


def test_video_abaixo_da_mediana_tem_razao_menor_que_um() -> None:
    assert razao_outlier(250, [1000, 1000]) == pytest.approx(0.25)


def test_sem_outros_videos_nao_ha_razao() -> None:
    assert razao_outlier(1000, []) is None


def test_mediana_zero_nao_ha_razao() -> None:
    assert razao_outlier(1000, [0, 0, 0]) is None
