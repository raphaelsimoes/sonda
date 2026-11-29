from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sonda.aplicacao.sugerir_palavras import cadastrar_sugestoes, sugerir_palavras
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.sugestoes import Sugestao
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20)


def _video(id: str, titulo: str, views: int, tipo: TipoVideo = TipoVideo.LONGO) -> Video:
    return Video(
        id=id,
        canal_id="UCa",
        views=views,
        publicado_em=AGORA - timedelta(days=60),
        tipo=tipo,
        titulo=titulo,
        canal_nome="Canal A",
    )


def _canal(titulos_dos_destaques: list[str], tipo: TipoVideo = TipoVideo.LONGO) -> list[Video]:
    """10 vídeos comuns de 1000 views e um destaque de 9000 para cada título pedido."""
    base = [_video(f"{tipo}-base{i}", f"Assunto {i}", 1000, tipo) for i in range(10)]
    destaques = [
        _video(f"{tipo}-top{i}", titulo, 9000, tipo)
        for i, titulo in enumerate(titulos_dos_destaques)
    ]
    return base + destaques


class FonteVideosFalsa:
    def __init__(self, videos: list[Video]) -> None:
        self._videos = videos

    def videos_do_canal(self, canal_id: str) -> Sequence[Video]:
        return self._videos


class RepositorioPalavrasFalso:
    def __init__(self, palavras: list[Palavra] | None = None) -> None:
        self.palavras = list(palavras or [])

    def carregar(self) -> list[Palavra]:
        return list(self.palavras)

    def salvar(self, palavras: list[Palavra]) -> None:
        self.palavras = list(palavras)


def _sugerir(
    videos: list[Video],
    cadastradas: list[Palavra] | None = None,
    **opcoes: int,
) -> list[Sugestao]:
    return sugerir_palavras(
        FonteVideosFalsa(videos),
        [Canal("UCa", "Canal A")],
        RepositorioPalavrasFalso(cadastradas),
        LIMIARES,
        AGORA,
        **opcoes,
    )


def test_sugere_as_palavras_repetidas_nos_titulos_dos_outliers_longos() -> None:
    videos = _canal(["Ranking dos melhores contos de terror", "Ranking dos piores filmes de terror"])
    termos = [s.termo for s in _sugerir(videos)]
    assert "ranking" in termos and "terror" in termos


def test_titulos_de_videos_comuns_nao_entram_na_conta() -> None:
    # "Assunto" aparece nos 10 vídeos comuns, mas nenhum deles é outlier.
    videos = _canal(["Ranking dos contos", "Ranking dos filmes"])
    assert "assunto" not in [s.termo for s in _sugerir(videos)]


def test_outliers_que_sao_shorts_ficam_de_fora() -> None:
    longos = _canal(["Ranking dos contos", "Ranking dos filmes"])
    shorts = _canal(["Segredo sombrio um", "Segredo sombrio dois"], TipoVideo.SHORT)
    termos = [s.termo for s in _sugerir(longos + shorts)]
    assert "segredo sombrio" not in termos and "segredo" not in termos
    assert "ranking" in termos


def test_palavra_ja_cadastrada_nao_e_sugerida_de_novo() -> None:
    videos = _canal(["Ranking dos contos", "Ranking dos filmes"])
    cadastradas = [Palavra("Ranking", Idioma.PT)]
    assert "ranking" not in [s.termo for s in _sugerir(videos, cadastradas)]


def test_sem_outliers_nao_sugere_nada() -> None:
    assert _sugerir(_canal([])) == []


def test_o_minimo_de_titulos_e_o_maximo_chegam_ao_extrator() -> None:
    videos = _canal(["Ranking dos contos", "Outro tema aqui"])
    assert _sugerir(videos) == []
    assert _sugerir(videos, minimo_titulos=1, maximo=1)


# --- cadastrar as sugestões escolhidas -----------------------------------------

SUGESTOES = [
    Sugestao("ranking", 3, Idioma.PT),
    Sugestao("cosmic horror", 2, Idioma.EN),
    Sugestao("cthulhu", 2, None),
]


def test_cadastra_as_escolhidas_com_o_idioma_inferido() -> None:
    repositorio = RepositorioPalavrasFalso()
    resultado = cadastrar_sugestoes(repositorio, SUGESTOES, [1, 2])
    assert resultado.cadastradas == [Palavra("ranking", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
    assert repositorio.palavras == resultado.cadastradas


def test_idioma_incerto_entra_como_portugues() -> None:
    repositorio = RepositorioPalavrasFalso()
    resultado = cadastrar_sugestoes(repositorio, SUGESTOES, [3])
    assert resultado.cadastradas == [Palavra("cthulhu", Idioma.PT)]


def test_numero_fora_da_lista_e_devolvido_e_os_validos_entram() -> None:
    repositorio = RepositorioPalavrasFalso()
    resultado = cadastrar_sugestoes(repositorio, SUGESTOES, [1, 0, 9])
    assert resultado.invalidos == [0, 9]
    assert resultado.cadastradas == [Palavra("ranking", Idioma.PT)]


def test_numero_repetido_conta_uma_vez() -> None:
    repositorio = RepositorioPalavrasFalso()
    resultado = cadastrar_sugestoes(repositorio, SUGESTOES, [1, 1])
    assert resultado.cadastradas == [Palavra("ranking", Idioma.PT)]


def test_palavra_que_ja_existe_vai_para_a_lista_de_ja_existiam() -> None:
    repositorio = RepositorioPalavrasFalso([Palavra("Ranking", Idioma.PT)])
    resultado = cadastrar_sugestoes(repositorio, SUGESTOES, [1, 2])
    assert resultado.ja_existiam == ["ranking"]
    assert resultado.cadastradas == [Palavra("cosmic horror", Idioma.EN)]
