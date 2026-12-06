from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from sonda.aplicacao.ver_alcance import SemAlcanceGuardado, ver_alcance
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Video
from sonda.dominio.tipo_video import TipoVideo


class _RepositorioFalso:
    def __init__(self, linhas: Sequence[AlcanceDiario], dias: Sequence[date]) -> None:
        self._linhas, self._dias = list(linhas), set(dias)

    def dias_baixados(self) -> set[date]:
        return set(self._dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        raise AssertionError("ver nunca grava")

    def carregar(self) -> list[AlcanceDiario]:
        return list(self._linhas)


class _FonteDeTitulos:
    def __init__(self, titulos: dict[str, str], erro: Exception | None = None) -> None:
        self._titulos, self._erro = titulos, erro
        self.pedidos: list[list[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        self.pedidos.append(list(ids))
        if self._erro:
            raise self._erro
        return [
            Video(i, "UCx", 0, datetime(2026, 1, 1, tzinfo=UTC), TipoVideo.LONGO, t, "Canal")
            for i, t in self._titulos.items()
            if i in ids
        ]


def _linha(dia: date, video: str, impressoes: int, ctr: float = 0.0) -> AlcanceDiario:
    return AlcanceDiario(dia, video, impressoes, ctr)


def _dias(inicio: date, fim: date) -> list[date]:
    return [date.fromordinal(n) for n in range(inicio.toordinal(), fim.toordinal() + 1)]


def test_sem_nenhum_dia_baixado_manda_baixar_e_nao_chama_a_api() -> None:
    fonte = _FonteDeTitulos({})

    with pytest.raises(SemAlcanceGuardado, match="canal baixar-ctr"):
        ver_alcance(_RepositorioFalso([], []), fonte, dias=28)

    assert fonte.pedidos == []


def test_usa_o_limite_de_poucos_dados_informado() -> None:
    dia = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(dia, "a", 150)], [dia])

    padrao = ver_alcance(repositorio, _FonteDeTitulos({"a": "A"}), dias=7)
    maior = ver_alcance(repositorio, _FonteDeTitulos({"a": "A"}), dias=7, limite_poucos_dados=200)

    assert padrao.videos[0].resumo.poucos_dados is False
    assert maior.videos[0].resumo.poucos_dados is True


def test_a_janela_termina_no_ultimo_dia_guardado_e_tem_o_tamanho_pedido() -> None:
    fim = date(2026, 12, 3)
    repositorio = _RepositorioFalso(
        [
            _linha(date(2026, 11, 26), "a", 50),  # fora: janela de 7 dias começa em 27/11
            _linha(date(2026, 11, 27), "a", 10),  # dentro (primeiro dia)
            _linha(fim, "a", 5),  # dentro (último dia)
        ],
        _dias(date(2026, 11, 3), fim),
    )

    painel = ver_alcance(repositorio, _FonteDeTitulos({"a": "Título A"}), dias=7)

    assert (painel.inicio, painel.fim) == (date(2026, 11, 27), fim)
    assert painel.videos[0].resumo.impressoes == 15


def test_junta_o_titulo_de_cada_video_e_pede_todos_de_uma_vez() -> None:
    dia = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(dia, "a", 30), _linha(dia, "b", 10)], [dia])
    fonte = _FonteDeTitulos({"a": "Título A", "b": "Título B"})

    painel = ver_alcance(repositorio, fonte, dias=28)

    assert [v.titulo for v in painel.videos] == ["Título A", "Título B"]
    assert len(fonte.pedidos) == 1
    assert sorted(fonte.pedidos[0]) == ["a", "b"]
    assert painel.titulos_disponiveis is True


def test_video_que_a_api_nao_devolve_aparece_pelo_id() -> None:
    dia = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(dia, "sumiu", 30)], [dia])

    painel = ver_alcance(repositorio, _FonteDeTitulos({}), dias=28)

    assert painel.videos[0].titulo == "Vídeo indisponível (sumiu)"


def test_se_os_titulos_falharem_os_numeros_continuam_e_o_painel_avisa() -> None:
    dia = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(dia, "a", 30, 0.1)], [dia])
    fonte = _FonteDeTitulos({}, erro=ErroSonda("Sem chave da Data API"))

    painel = ver_alcance(repositorio, fonte, dias=28)

    assert painel.titulos_disponiveis is False
    assert painel.videos[0].titulo == "a"
    assert painel.videos[0].resumo.cliques == 3


def test_janela_sem_nenhuma_impressao_nao_gasta_cota_com_titulos() -> None:
    fonte = _FonteDeTitulos({})
    repositorio = _RepositorioFalso([], _dias(date(2026, 11, 3), date(2026, 11, 24)))

    painel = ver_alcance(repositorio, fonte, dias=28)

    assert painel.videos == []
    assert fonte.pedidos == []
    assert painel.primeiro_dia_com_impressoes is None


def test_historico_mais_curto_que_o_pedido_mostra_so_o_que_existe_de_verdade() -> None:
    fim = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(fim, "a", 5)], _dias(date(2026, 11, 3), fim))

    painel = ver_alcance(repositorio, _FonteDeTitulos({"a": "A"}), dias=90)

    assert painel.inicio == date(2026, 11, 3)  # primeiro dia baixado, não 05/09
    assert painel.dias_cobertos == 31


def test_com_historico_de_sobra_os_dias_cobertos_sao_os_pedidos() -> None:
    fim = date(2026, 12, 3)
    repositorio = _RepositorioFalso([_linha(fim, "a", 5)], _dias(date(2026, 11, 3), fim))

    painel = ver_alcance(repositorio, _FonteDeTitulos({"a": "A"}), dias=7)

    assert (painel.inicio, painel.dias_cobertos) == (date(2026, 11, 27), 7)


def test_informa_o_primeiro_dia_com_impressoes_dentro_da_janela() -> None:
    fim = date(2026, 12, 3)
    repositorio = _RepositorioFalso(
        [_linha(date(2026, 11, 25), "a", 5), _linha(date(2026, 11, 30), "b", 9), _linha(fim, "a", 1)],
        _dias(date(2026, 11, 3), fim),
    )

    painel = ver_alcance(repositorio, _FonteDeTitulos({"a": "A", "b": "B"}), dias=28)

    assert painel.primeiro_dia_com_impressoes == date(2026, 11, 25)


def test_primeiro_dia_com_impressoes_ignora_o_que_esta_fora_da_janela() -> None:
    fim = date(2026, 12, 3)
    repositorio = _RepositorioFalso(
        [_linha(date(2026, 11, 20), "a", 5), _linha(date(2026, 11, 30), "a", 9)],
        _dias(date(2026, 11, 3), fim),
    )

    painel = ver_alcance(repositorio, _FonteDeTitulos({"a": "A"}), dias=7)

    assert painel.primeiro_dia_com_impressoes == date(2026, 11, 30)
