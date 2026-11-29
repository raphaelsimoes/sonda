from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from sonda import composicao
from sonda.apresentacao.cli import SUBCOMANDOS, criar_parser, main
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.tipo_video import TipoVideo
from sonda.infraestrutura.config import Configuracao, CotaConfig
from sonda.infraestrutura.youtube.data_api import CanalNaoEncontrado


@pytest.mark.parametrize("comando", SUBCOMANDOS)
def test_reconhece_cada_subcomando(comando: str) -> None:
    args = criar_parser().parse_args([comando])
    assert args.comando == comando


def test_sem_subcomando_mostra_erro() -> None:
    with pytest.raises(SystemExit) as saida:
        main([])
    assert saida.value.code == 2


def test_subcomando_nao_implementado_retorna_1(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["canal"]) == 1
    assert "ainda não foi implementado" in capsys.readouterr().err


# --- sonda outliers -------------------------------------------------------


class _FonteFalsa:
    def __init__(self, views_do_destaque: int = 5000, erro: Exception | None = None) -> None:
        self._views_do_destaque, self._erro = views_do_destaque, erro

    def videos_do_canal(self, canal_id: str) -> Sequence[Video]:
        if self._erro:
            raise self._erro
        publicado_em = datetime.now(UTC) - timedelta(days=30)
        todas_as_views = [self._views_do_destaque] + [1000] * 9
        return [
            Video(
                id=f"{canal_id}{i}",
                canal_id=canal_id,
                views=views,
                publicado_em=publicado_em,
                tipo=TipoVideo.LONGO,
                titulo=f"O Rei de Amarelo, parte {i}",
                canal_nome="Arquivo Proibido",
            )
            for i, views in enumerate(todas_as_views)
        ]


class _RepositorioFalso:
    def __init__(self) -> None:
        self.canais: list[Canal] = []

    def carregar(self) -> list[Canal]:
        return list(self.canais)

    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


class _FonteCanaisFalsa:
    def canal(self, canal_id: str) -> Canal:
        return Canal(canal_id, "Arquivo Proibido")


class _RepositorioPalavrasFalso:
    def __init__(self) -> None:
        self.palavras: list[Palavra] = []

    def carregar(self) -> list[Palavra]:
        return list(self.palavras)

    def salvar(self, palavras: list[Palavra]) -> None:
        self.palavras = list(palavras)


@pytest.fixture
def repositorio() -> _RepositorioFalso:
    return _RepositorioFalso()


@pytest.fixture
def palavras() -> _RepositorioPalavrasFalso:
    return _RepositorioPalavrasFalso()


@pytest.fixture
def ambiente_falso(
    monkeypatch: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    palavras: _RepositorioPalavrasFalso,
) -> pytest.MonkeyPatch:
    config = Configuracao(Limiares(3.0, 14, 10, 20), CotaConfig(100, 0.10))
    monkeypatch.setattr(composicao, "configuracao", lambda: config)
    monkeypatch.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa())
    monkeypatch.setattr(composicao, "fonte_de_canais", lambda: _FonteCanaisFalsa())
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: repositorio)
    monkeypatch.setattr(composicao, "repositorio_palavras", lambda: palavras)
    return monkeypatch


def test_outliers_mostra_razao_e_link(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["outliers", "--canal", "UCa"]) == 0
    saida = capsys.readouterr().out
    assert "5.0x" in saida
    assert "https://youtu.be/UCa0" in saida
    assert "O Rei de Amarelo, parte 0" in saida
    assert "Arquivo Proibido" in saida


def test_outliers_sem_outlier_avisa(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ambiente_falso.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa(1000))
    assert main(["outliers", "--canal", "UCa"]) == 0
    assert "Nenhum outlier" in capsys.readouterr().out


def test_outliers_sem_canal_e_com_lista_vazia_explica_como_adicionar(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["outliers"]) == 1
    assert "lista adicionar" in capsys.readouterr().err


def test_outliers_sem_canal_usa_a_lista(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCa", "Arquivo Proibido")]
    assert main(["outliers"]) == 0
    assert "https://youtu.be/UCa0" in capsys.readouterr().out


def test_erro_esperado_vira_mensagem_sem_traceback(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    erro = CanalNaoEncontrado("Canal não encontrado na Data API: UCsumiu")
    ambiente_falso.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa(erro=erro))
    assert main(["outliers", "--canal", "UCsumiu"]) == 1
    assert "UCsumiu" in capsys.readouterr().err


# --- sonda lista ------------------------------------------------------------


def test_lista_vazia_avisa(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["lista"]) == 0
    assert "vazia" in capsys.readouterr().out


def test_lista_adicionar_e_mostrar(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["lista", "adicionar", "UCx"]) == 0
    assert "Arquivo Proibido" in capsys.readouterr().out
    assert main(["lista"]) == 0
    saida = capsys.readouterr().out
    assert "UCx" in saida and "Arquivo Proibido" in saida


def test_lista_adicionar_repetido_e_erro(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["lista", "adicionar", "UCx"])
    assert main(["lista", "adicionar", "UCx"]) == 1
    assert "já está na lista" in capsys.readouterr().err


def test_lista_remover(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCx", "Arquivo Proibido")]
    assert main(["lista", "remover", "UCx"]) == 0
    assert "Arquivo Proibido" in capsys.readouterr().out
    assert repositorio.canais == []


# --- sonda palavras ---------------------------------------------------------


def test_palavras_vazio_explica_como_adicionar(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["palavras"]) == 0
    assert "palavras adicionar" in capsys.readouterr().out


def test_palavras_adicionar_e_mostrar_com_o_idioma(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["palavras", "adicionar", "horror cósmico", "--idioma", "pt"]) == 0
    assert "horror cósmico" in capsys.readouterr().out
    assert main(["palavras", "adicionar", "cosmic horror", "--idioma", "en"]) == 0
    capsys.readouterr()
    assert main(["palavras"]) == 0
    saida = capsys.readouterr().out
    assert "[pt] horror cósmico" in saida
    assert "[en] cosmic horror" in saida


def test_palavras_mostrar_pode_filtrar_por_idioma(
    ambiente_falso: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    palavras.palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
    assert main(["palavras", "--idioma", "en"]) == 0
    saida = capsys.readouterr().out
    assert "cosmic horror" in saida
    assert "lovecraft" not in saida


def test_palavras_adicionar_exige_o_idioma(ambiente_falso: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["palavras", "adicionar", "lovecraft"])
    assert saida.value.code == 2


def test_palavras_adicionar_repetida_e_termo_vazio_sao_erros(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["palavras", "adicionar", "lovecraft", "--idioma", "pt"])
    assert main(["palavras", "adicionar", "LOVECRAFT", "--idioma", "pt"]) == 1
    assert "já está cadastrada" in capsys.readouterr().err
    assert main(["palavras", "adicionar", "  ", "--idioma", "pt"]) == 1
    assert "vazio" in capsys.readouterr().err


def test_palavras_remover(
    ambiente_falso: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    palavras.palavras = [Palavra("lovecraft", Idioma.PT)]
    assert main(["palavras", "remover", "lovecraft", "--idioma", "pt"]) == 0
    assert "lovecraft" in capsys.readouterr().out
    assert palavras.palavras == []
    assert main(["palavras", "remover", "lovecraft", "--idioma", "pt"]) == 1
    assert "não está cadastrada" in capsys.readouterr().err


def test_idioma_invalido_explica_as_opcoes_em_portugues(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["palavras", "adicionar", "lovecraft", "--idioma", "fr"])
    assert saida.value.code == 2
    assert "use pt ou en" in capsys.readouterr().err
