from datetime import UTC, datetime, timedelta

import pytest

from sonda.dominio.tipo_video import TipoVideo, classificar_tipo

ANTES_DA_MUDANCA = datetime(2024, 10, 14, 12, 0, tzinfo=UTC)
DIA_DA_MUDANCA = datetime(2024, 10, 15, 0, 0, tzinfo=UTC)
RECENTE = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("segundos", "publicado_em", "esperado"),
    [
        (60, ANTES_DA_MUDANCA, TipoVideo.SHORT),
        (61, ANTES_DA_MUDANCA, TipoVideo.LONGO),
        (120, ANTES_DA_MUDANCA, TipoVideo.LONGO),
        (180, DIA_DA_MUDANCA, TipoVideo.SHORT),
        (181, DIA_DA_MUDANCA, TipoVideo.LONGO),
        (45, RECENTE, TipoVideo.SHORT),
        (12 * 60, RECENTE, TipoVideo.LONGO),
    ],
)
def test_classifica_pela_duracao_e_pela_data(
    segundos: int, publicado_em: datetime, esperado: TipoVideo
) -> None:
    assert classificar_tipo(timedelta(seconds=segundos), publicado_em) is esperado
