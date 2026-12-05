import pytest

from sonda.dominio.fontes_de_trafego import rotulo_da_fonte


@pytest.mark.parametrize(
    ("tipo", "esperado"),
    [
        ("YT_SEARCH", "Busca do YouTube"),
        ("RELATED_VIDEO", "Vídeos relacionados"),
        ("SUBSCRIBER", "Inscritos (início e inscrições)"),
        ("SHORTS", "Feed de Shorts"),
        ("EXT_URL", "Sites externos"),
        ("NO_LINK_OTHER", "Direto ou desconhecido"),
    ],
)
def test_traduz_as_fontes_conhecidas(tipo: str, esperado: str) -> None:
    assert rotulo_da_fonte(tipo) == esperado


def test_fonte_nova_do_youtube_aparece_com_o_codigo_original() -> None:
    assert rotulo_da_fonte("ALGO_NOVO") == "ALGO_NOVO"
