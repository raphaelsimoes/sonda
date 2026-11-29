from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from sonda.aplicacao.descobrir_candidatos import descobrir_candidatos
from sonda.aplicacao.planejar_busca import CotaDeBuscaInsuficiente
from sonda.dominio.aparicoes import Achado
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.janelas import Janela
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
JANELA = Janela(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC))
LOVECRAFT = Palavra("lovecraft", Idioma.PT)
CTHULHU = Palavra("cthulhu", Idioma.PT)


def _video(id: str, canal_id: str, views: int, tipo: TipoVideo = TipoVideo.LONGO) -> Video:
    return Video(
        id=id,
        canal_id=canal_id,
        views=views,
        publicado_em=AGORA - timedelta(days=60),
        tipo=tipo,
        titulo=f"Título {id}",
        canal_nome=f"Canal {canal_id}",
    )


class FonteBuscaFalsa:
    def __init__(self, resultados: dict[str, list[Achado]]) -> None:
        self._resultados = resultados
        self.buscas: list[str] = []

    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
        self.buscas.append(termo)
        return self._resultados.get(termo, [])


class FonteCandidatosFalsa:
    def __init__(self, videos: list[Video], inscritos: dict[str, int | None]) -> None:
        self._videos, self._inscritos = videos, inscritos
        self.canais_consultados: list[str] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        return [video for video in self._videos if video.id in ids]

    def inscritos_dos_canais(self, canal_ids: Sequence[str]) -> dict[str, int | None]:
        self.canais_consultados.extend(canal_ids)
        return {canal_id: self._inscritos.get(canal_id) for canal_id in canal_ids}


class RepositorioCandidatosFalso:
    def __init__(self, candidatos: list[Candidato] | None = None) -> None:
        self.candidatos = list(candidatos or [])

    def carregar(self) -> list[Candidato]:
        return list(self.candidatos)

    def salvar(self, candidatos: list[Candidato]) -> None:
        self.candidatos = list(candidatos)


class RepositorioListaFalso:
    def __init__(self, canais: list[Canal] | None = None) -> None:
        self.canais = list(canais or [])

    def carregar(self) -> list[Canal]:
        return list(self.canais)

    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


def _descobrir(
    busca: FonteBuscaFalsa,
    candidatos_fonte: FonteCandidatosFalsa,
    repositorio: RepositorioCandidatosFalso | None = None,
    lista: RepositorioListaFalso | None = None,
    palavras: list[Palavra] | None = None,
    buscas_disponiveis: int | None = 90,
    minimo_termos: int = 1,
):
    return descobrir_candidatos(
        fonte_busca=busca,
        fonte_candidatos=candidatos_fonte,
        candidatos=repositorio or RepositorioCandidatosFalso(),
        lista=lista or RepositorioListaFalso(),
        palavras=palavras or [LOVECRAFT],
        janelas=[JANELA],
        buscas_disponiveis=buscas_disponiveis,
        idade_minima_dias=14,
        agora=AGORA,
        minimo_termos=minimo_termos,
    )


def test_acha_triou_e_guarda_o_canal_como_candidato_pendente() -> None:
    busca = FonteBuscaFalsa({"lovecraft": [Achado("v1", "UCa")]})
    fonte = FonteCandidatosFalsa([_video("v1", "UCa", 5000)], {"UCa": 1000})
    repositorio = RepositorioCandidatosFalso()
    resultado = _descobrir(busca, fonte, repositorio)
    assert repositorio.candidatos == [
        Candidato(Canal("UCa", "Canal UCa"), "v1", "Título v1", 5.0, ("lovecraft",))
    ]
    assert resultado.registrados == repositorio.candidatos
    assert resultado.buscas_feitas == 1


def test_guarda_os_termos_distintos_em_que_cada_canal_apareceu() -> None:
    busca = FonteBuscaFalsa(
        {"lovecraft": [Achado("v1", "UCa")], "cthulhu": [Achado("v2", "UCa")]}
    )
    fonte = FonteCandidatosFalsa([_video("v1", "UCa", 5000)], {"UCa": 1000})
    repositorio = RepositorioCandidatosFalso()
    _descobrir(busca, fonte, repositorio, palavras=[LOVECRAFT, CTHULHU])
    assert repositorio.candidatos[0].termos == ("lovecraft", "cthulhu")


def test_canal_conhecido_nao_volta_nem_gasta_cota_com_inscritos() -> None:
    busca = FonteBuscaFalsa({"lovecraft": [Achado("v1", "UCl"), Achado("v2", "UCr")]})
    fonte = FonteCandidatosFalsa(
        [_video("v1", "UCl", 5000), _video("v2", "UCr", 5000)], {"UCl": 1000, "UCr": 1000}
    )
    rejeitado = Candidato(Canal("UCr", "R"), "x", "x", 1.0, ("a",), Decisao.REJEITADO)
    repositorio = RepositorioCandidatosFalso([rejeitado])
    lista = RepositorioListaFalso([Canal("UCl", "Na lista")])
    resultado = _descobrir(busca, fonte, repositorio, lista)
    assert resultado.registrados == []
    assert fonte.canais_consultados == []
    assert repositorio.candidatos == [rejeitado]


def test_guarda_tambem_os_canais_achados_pelos_shorts() -> None:
    busca = FonteBuscaFalsa({"lovecraft": [Achado("s1", "UCs")]})
    fonte = FonteCandidatosFalsa([_video("s1", "UCs", 9000, TipoVideo.SHORT)], {"UCs": 1000})
    repositorio = RepositorioCandidatosFalso()
    _descobrir(busca, fonte, repositorio)
    assert [c.canal.id for c in repositorio.candidatos] == ["UCs"]


def test_canal_sem_inscritos_vai_para_o_resultado_e_nao_para_os_candidatos() -> None:
    busca = FonteBuscaFalsa({"lovecraft": [Achado("v1", "UCo")]})
    fonte = FonteCandidatosFalsa([_video("v1", "UCo", 5000)], {"UCo": None})
    repositorio = RepositorioCandidatosFalso()
    resultado = _descobrir(busca, fonte, repositorio)
    assert repositorio.candidatos == []
    assert resultado.sem_inscritos == [Canal("UCo", "Canal UCo")]


def test_minimo_de_termos_corta_o_canal_que_apareceu_em_um_termo_so() -> None:
    busca = FonteBuscaFalsa(
        {"lovecraft": [Achado("v1", "UCa"), Achado("v2", "UCb")], "cthulhu": [Achado("v3", "UCa")]}
    )
    fonte = FonteCandidatosFalsa(
        [_video("v1", "UCa", 5000), _video("v2", "UCb", 9000)], {"UCa": 1000, "UCb": 1000}
    )
    repositorio = RepositorioCandidatosFalso()
    _descobrir(busca, fonte, repositorio, palavras=[LOVECRAFT, CTHULHU], minimo_termos=2)
    assert [c.canal.id for c in repositorio.candidatos] == ["UCa"]


def test_sem_palavras_nao_busca_nem_guarda_nada() -> None:
    busca = FonteBuscaFalsa({})
    repositorio = RepositorioCandidatosFalso()
    resultado = descobrir_candidatos(
        fonte_busca=busca,
        fonte_candidatos=FonteCandidatosFalsa([], {}),
        candidatos=repositorio,
        lista=RepositorioListaFalso(),
        palavras=[],
        janelas=[JANELA],
        buscas_disponiveis=90,
        idade_minima_dias=14,
        agora=AGORA,
    )
    assert busca.buscas == []
    assert resultado.registrados == []
    assert resultado.buscas_feitas == 0


def test_conta_acima_do_saldo_recusa_sem_buscar_nem_guardar() -> None:
    busca = FonteBuscaFalsa({"lovecraft": [Achado("v1", "UCa")]})
    fonte = FonteCandidatosFalsa([_video("v1", "UCa", 5000)], {"UCa": 1000})
    repositorio = RepositorioCandidatosFalso()
    with pytest.raises(CotaDeBuscaInsuficiente):
        _descobrir(busca, fonte, repositorio, palavras=[LOVECRAFT, CTHULHU], buscas_disponiveis=1)
    assert busca.buscas == []
    assert repositorio.candidatos == []
