from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sonda.aplicacao.gerar_relatorio import gerar_relatorio_outliers, montar_relatorio_outliers
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.relatorio import RelatorioOutliers
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20)


def _canal_com_destaque(canal_id: str, views_do_destaque: int) -> list[Video]:
    """10 vídeos longos de 30 dias atrás: um destaque e nove de 1000 views."""
    publicado_em = AGORA - timedelta(days=30)
    return [
        Video(
            id=f"{canal_id}-{i}",
            canal_id=canal_id,
            views=views,
            publicado_em=publicado_em,
            tipo=TipoVideo.LONGO,
            titulo=f"Vídeo {i} de {canal_id}",
            canal_nome=f"Canal {canal_id}",
        )
        for i, views in enumerate([views_do_destaque] + [1000] * 9)
    ]


class FonteVideosFalsa:
    def __init__(self, videos_por_canal: dict[str, list[Video]]) -> None:
        self._videos_por_canal = videos_por_canal
        self.consultados: list[str] = []

    def videos_do_canal(self, canal_id: str) -> Sequence[Video]:
        self.consultados.append(canal_id)
        return self._videos_por_canal.get(canal_id, [])


class GravadorFalso:
    def __init__(self) -> None:
        self.recebidos: list[RelatorioOutliers] = []

    def gravar_outliers(self, relatorio: RelatorioOutliers) -> list[Path]:
        self.recebidos.append(relatorio)
        return [Path("a.md"), Path("a.csv")]


def test_monta_o_relatorio_com_data_limiares_canais_e_outliers() -> None:
    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 5000)})
    canais = [Canal("UCa", "Arquivo Proibido")]
    relatorio = montar_relatorio_outliers(fonte, canais, LIMIARES, AGORA)
    assert relatorio.gerado_em == AGORA
    assert relatorio.limiares == LIMIARES
    assert relatorio.canais == canais
    assert [o.video.id for o in relatorio.outliers] == ["UCa-0"]
    assert relatorio.outliers[0].razao == 5.0


def test_outliers_de_todos_os_canais_vem_da_maior_para_a_menor_razao() -> None:
    fonte = FonteVideosFalsa(
        {"UCa": _canal_com_destaque("UCa", 4000), "UCb": _canal_com_destaque("UCb", 9000)}
    )
    canais = [Canal("UCa", "A"), Canal("UCb", "B")]
    relatorio = montar_relatorio_outliers(fonte, canais, LIMIARES, AGORA)
    assert [o.video.canal_id for o in relatorio.outliers] == ["UCb", "UCa"]
    assert fonte.consultados == ["UCa", "UCb"]


def test_canal_sem_outlier_aparece_na_lista_de_analisados_com_zero_outliers() -> None:
    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 1000)})
    relatorio = montar_relatorio_outliers(fonte, [Canal("UCa", "A")], LIMIARES, AGORA)
    assert relatorio.canais == [Canal("UCa", "A")]
    assert relatorio.outliers == []


def test_gerar_manda_gravar_e_devolve_os_caminhos_e_a_quantidade() -> None:
    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 5000)})
    gravador = GravadorFalso()
    resultado = gerar_relatorio_outliers(fonte, gravador, [Canal("UCa", "A")], LIMIARES, AGORA)
    assert resultado.caminhos == [Path("a.md"), Path("a.csv")]
    assert resultado.quantidade == 1
    assert [o.video.id for o in gravador.recebidos[0].outliers] == ["UCa-0"]


class LeiturasFalsas:
    def __init__(self) -> None:
        self.guardada: RelatorioOutliers | None = None
        self.gravacoes = 0

    def carregar(self) -> RelatorioOutliers | None:
        return self.guardada

    def salvar(self, leitura: RelatorioOutliers) -> None:
        self.guardada = leitura
        self.gravacoes += 1


def test_ler_outliers_calcula_e_guarda_a_leitura() -> None:
    from sonda.aplicacao.gerar_relatorio import ler_outliers

    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 9000)})
    leituras = LeiturasFalsas()

    leitura = ler_outliers(fonte, [Canal("UCa", "Canal A")], LIMIARES, AGORA, leituras)

    assert [o.video.id for o in leitura.outliers] == ["UCa-0"]
    assert leituras.guardada == leitura
    assert (leitura.gerado_em, leitura.limiares, leitura.canais) == (AGORA, LIMIARES, [Canal("UCa", "Canal A")])


def test_ler_outliers_sem_repositorio_so_calcula() -> None:
    from sonda.aplicacao.gerar_relatorio import ler_outliers

    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 9000)})

    assert len(ler_outliers(fonte, [Canal("UCa", "Canal A")], LIMIARES, AGORA).outliers) == 1


def test_a_leitura_nova_substitui_a_guardada() -> None:
    from sonda.aplicacao.gerar_relatorio import ler_outliers

    leituras = LeiturasFalsas()
    ler_outliers(FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 9000)}), [Canal("UCa", "A")], LIMIARES, AGORA, leituras)
    ler_outliers(FonteVideosFalsa({"UCb": _canal_com_destaque("UCb", 8000)}), [Canal("UCb", "B")], LIMIARES, AGORA, leituras)

    assert [o.video.canal_id for o in leituras.guardada.outliers] == ["UCb"]
    assert leituras.gravacoes == 2


def test_gerar_relatorio_tambem_guarda_a_leitura() -> None:
    leituras = LeiturasFalsas()
    fonte = FonteVideosFalsa({"UCa": _canal_com_destaque("UCa", 9000)})

    gerar_relatorio_outliers(
        fonte, GravadorFalso(), [Canal("UCa", "A")], LIMIARES, AGORA, leituras
    )

    assert leituras.guardada is not None and len(leituras.guardada.outliers) == 1
