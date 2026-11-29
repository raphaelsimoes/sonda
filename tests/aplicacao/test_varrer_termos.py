from datetime import UTC, datetime

import pytest

from sonda.aplicacao.planejar_busca import CotaDeBuscaInsuficiente
from sonda.aplicacao.varrer_termos import varrer_termos
from sonda.dominio.aparicoes import Achado
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma, Palavra

J1 = Janela(datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 4, 1, tzinfo=UTC))
J2 = Janela(datetime(2025, 4, 1, tzinfo=UTC), datetime(2025, 7, 1, tzinfo=UTC))


class FonteBuscaFalsa:
    """Responde por (termo, idioma); a janela só é registrada, não muda o resultado."""

    def __init__(self, resultados: dict[tuple[str, Idioma], list[Achado]]) -> None:
        self._resultados = resultados
        self.buscas: list[tuple[str, Idioma, Janela | None]] = []

    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
        self.buscas.append((termo, idioma, janela))
        return self._resultados.get((termo, idioma), [])


def _achado(video_id: str, canal_id: str) -> Achado:
    return Achado(video_id, canal_id)


def test_faz_uma_busca_por_palavra_com_o_idioma_dela() -> None:
    fonte = FonteBuscaFalsa({})
    palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
    varrer_termos(fonte, palavras)
    assert fonte.buscas == [
        ("lovecraft", Idioma.PT, None),
        ("cosmic horror", Idioma.EN, None),
    ]


def test_junta_os_videos_sem_repetir_na_ordem_em_que_apareceram() -> None:
    fonte = FonteBuscaFalsa(
        {
            ("lovecraft", Idioma.PT): [_achado("v1", "A"), _achado("v2", "B")],
            ("cthulhu", Idioma.PT): [_achado("v2", "B"), _achado("v3", "C")],
        }
    )
    varredura = varrer_termos(
        fonte, [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT)]
    )
    assert varredura.video_ids == ["v1", "v2", "v3"]


def test_conta_os_termos_distintos_de_cada_canal() -> None:
    fonte = FonteBuscaFalsa(
        {
            ("lovecraft", Idioma.PT): [_achado("v1", "A"), _achado("v2", "B")],
            ("cthulhu", Idioma.PT): [_achado("v3", "A")],
        }
    )
    varredura = varrer_termos(
        fonte, [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT)]
    )
    assert varredura.termos_por_canal == {"A": ("lovecraft", "cthulhu"), "B": ("lovecraft",)}


def test_o_mesmo_termo_em_pt_e_en_conta_uma_vez() -> None:
    fonte = FonteBuscaFalsa(
        {
            ("cthulhu", Idioma.PT): [_achado("v1", "A")],
            ("cthulhu", Idioma.EN): [_achado("v2", "A")],
        }
    )
    varredura = varrer_termos(
        fonte, [Palavra("cthulhu", Idioma.PT), Palavra("cthulhu", Idioma.EN)]
    )
    assert varredura.termos_por_canal == {"A": ("cthulhu",)}
    assert varredura.video_ids == ["v1", "v2"]


def test_sem_palavras_nao_faz_busca() -> None:
    fonte = FonteBuscaFalsa({})
    varredura = varrer_termos(fonte, [])
    assert fonte.buscas == []
    assert varredura.video_ids == []
    assert varredura.termos_por_canal == {}
    assert varredura.buscas_feitas == 0


# --- janelas de data e cota de busca (ideia 5) --------------------------------


def test_com_janelas_busca_cada_palavra_em_cada_janela_palavra_por_palavra() -> None:
    fonte = FonteBuscaFalsa({})
    palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT)]
    varredura = varrer_termos(fonte, palavras, janelas=[J1, J2])
    assert fonte.buscas == [
        ("lovecraft", Idioma.PT, J1),
        ("lovecraft", Idioma.PT, J2),
        ("cthulhu", Idioma.PT, J1),
        ("cthulhu", Idioma.PT, J2),
    ]
    assert varredura.buscas_feitas == 4


def test_a_janela_nao_conta_como_aparicao_extra() -> None:
    class FontePorJanela(FonteBuscaFalsa):
        def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
            super().buscar(termo, idioma, janela)
            return [_achado(f"v-{janela.inicio.month}", "A")] if janela else []

    varredura = varrer_termos(
        FontePorJanela({}), [Palavra("lovecraft", Idioma.PT)], janelas=[J1, J2]
    )
    assert varredura.video_ids == ["v-1", "v-4"]
    assert varredura.termos_por_canal == {"A": ("lovecraft",)}


def test_recusa_antes_da_primeira_busca_se_a_conta_passa_do_saldo() -> None:
    fonte = FonteBuscaFalsa({})
    palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT)]
    with pytest.raises(CotaDeBuscaInsuficiente, match="4 buscas.*3"):
        varrer_termos(fonte, palavras, janelas=[J1, J2], buscas_disponiveis=3)
    assert fonte.buscas == []


def test_roda_quando_a_conta_cabe_no_saldo() -> None:
    fonte = FonteBuscaFalsa({})
    palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT)]
    varredura = varrer_termos(fonte, palavras, janelas=[J1, J2], buscas_disponiveis=4)
    assert varredura.buscas_feitas == 4
