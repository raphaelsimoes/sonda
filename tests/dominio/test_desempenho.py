import pytest

from sonda.dominio.desempenho import DesempenhoVideo, rotulo_do_tipo


@pytest.mark.parametrize(
    ("codigo", "rotulo"),
    [
        ("VIDEO_ON_DEMAND", "Longo"),
        ("SHORTS", "Short"),
        ("LIVE_STREAM", "Ao vivo"),
        ("STORY", "Story"),
        (None, "-"),
        ("NOVO_TIPO_DO_YOUTUBE", "NOVO_TIPO_DO_YOUTUBE"),  # fonte nova: mostra o código original
    ],
)
def test_rotulo_do_tipo_em_portugues(codigo: str | None, rotulo: str) -> None:
    assert rotulo_do_tipo(codigo) == rotulo


def test_o_tipo_e_opcional_e_comeca_desconhecido() -> None:
    assert DesempenhoVideo("a", 1, 1, 1.0, 1.0, 0).tipo is None
