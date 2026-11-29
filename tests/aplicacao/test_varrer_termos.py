from sonda.aplicacao.varrer_termos import varrer_termos
from sonda.dominio.aparicoes import Achado
from sonda.dominio.palavras import Idioma, Palavra


class FonteBuscaFalsa:
    def __init__(self, resultados: dict[tuple[str, Idioma], list[Achado]]) -> None:
        self._resultados = resultados
        self.buscas: list[tuple[str, Idioma]] = []

    def buscar(self, termo: str, idioma: Idioma) -> list[Achado]:
        self.buscas.append((termo, idioma))
        return self._resultados.get((termo, idioma), [])


def _achado(video_id: str, canal_id: str) -> Achado:
    return Achado(video_id, canal_id)


def test_faz_uma_busca_por_palavra_com_o_idioma_dela() -> None:
    fonte = FonteBuscaFalsa({})
    palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
    varrer_termos(fonte, palavras)
    assert fonte.buscas == [("lovecraft", Idioma.PT), ("cosmic horror", Idioma.EN)]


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
