from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.dominio.modelos import Outlier, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20)


class FonteFalsa:
    """Fonte em memória: sem rede, sem cota. Registra os canais consultados."""

    def __init__(self, videos_por_canal: dict[str, list[Video]]) -> None:
        self._videos_por_canal = videos_por_canal
        self.consultados: list[str] = []

    def videos_do_canal(self, canal_id: str) -> Sequence[Video]:
        self.consultados.append(canal_id)
        return self._videos_por_canal[canal_id]


def _canal(canal_id: str, views_do_destaque: int) -> list[Video]:
    """Canal com um vídeo de destaque e 9 vídeos de 1000 views."""
    todas_as_views = [views_do_destaque] + [1000] * 9
    return [
        Video(
            id=f"{canal_id}{i}",
            canal_id=canal_id,
            views=views,
            publicado_em=AGORA - timedelta(days=30),
            tipo=TipoVideo.LONGO,
            titulo=f"Vídeo {i}",
            canal_nome=f"Canal {canal_id}",
        )
        for i, views in enumerate(todas_as_views)
    ]


def test_devolve_outliers_de_varios_canais_da_maior_para_a_menor_razao() -> None:
    canal_a, canal_b = _canal("A", 5000), _canal("B", 3000)
    fonte = FonteFalsa({"A": canal_a, "B": canal_b})

    outliers = calcular_outliers(fonte, ["B", "A"], LIMIARES, AGORA)

    assert outliers == [Outlier(canal_a[0], 5.0), Outlier(canal_b[0], 3.0)]


def test_canal_sem_outlier_nao_aparece() -> None:
    fonte = FonteFalsa({"A": _canal("A", 1000)})
    assert calcular_outliers(fonte, ["A"], LIMIARES, AGORA) == []


def test_consulta_so_os_canais_pedidos() -> None:
    fonte = FonteFalsa({"A": _canal("A", 1000), "B": _canal("B", 1000), "C": _canal("C", 1000)})
    calcular_outliers(fonte, ["A", "B"], LIMIARES, AGORA)
    assert fonte.consultados == ["A", "B"]
