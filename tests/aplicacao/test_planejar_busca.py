from datetime import UTC, datetime

from sonda.aplicacao.planejar_busca import planejar_busca
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma, Palavra

PALAVRAS = [Palavra("lovecraft", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
JANELAS = [
    Janela(datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 4, 1, tzinfo=UTC)),
    Janela(datetime(2025, 4, 1, tzinfo=UTC), datetime(2025, 7, 1, tzinfo=UTC)),
    Janela(datetime(2025, 7, 1, tzinfo=UTC), datetime(2025, 10, 1, tzinfo=UTC)),
]


def test_sem_janelas_e_uma_busca_por_palavra() -> None:
    assert planejar_busca(PALAVRAS, [], buscas_disponiveis=100).buscas == 2


def test_com_janelas_e_palavras_vezes_janelas() -> None:
    assert planejar_busca(PALAVRAS, JANELAS, buscas_disponiveis=100).buscas == 6


def test_sem_palavras_nao_gasta_busca() -> None:
    assert planejar_busca([], JANELAS, buscas_disponiveis=100).buscas == 0


def test_cabe_quando_a_conta_e_igual_ao_saldo() -> None:
    assert planejar_busca(PALAVRAS, JANELAS, buscas_disponiveis=6).cabe


def test_nao_cabe_quando_passa_do_saldo() -> None:
    plano = planejar_busca(PALAVRAS, JANELAS, buscas_disponiveis=5)
    assert not plano.cabe
    assert (plano.buscas, plano.disponiveis) == (6, 5)


def test_sem_saldo_informado_nao_ha_teto() -> None:
    assert planejar_busca(PALAVRAS, JANELAS, buscas_disponiveis=None).cabe
