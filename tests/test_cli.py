import re
import ssl
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from sonda import composicao
from sonda.apresentacao.cli import SUBCOMANDOS, criar_parser, main
from sonda.dominio.aparicoes import Achado
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.tipo_video import TipoVideo
from sonda.infraestrutura.config import Configuracao, CotaConfig
from sonda.infraestrutura.relatorios.gravador import GravadorRelatoriosArquivos
from sonda.infraestrutura.youtube.data_api import CanalNaoEncontrado
from sonda.aplicacao.ativar_relatorio_alcance import ResultadoAtivacao
from sonda.aplicacao.baixar_alcance import ResultadoDownload
from sonda.aplicacao.ver_alcance import PainelAlcance, SemAlcanceGuardado, VideoComAlcance
from sonda.aplicacao.baixar_desempenho import ResultadoDesempenho
from sonda.aplicacao.ver_funil import PainelFunil, VideoNoFunil
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.aplicacao.atualizar_canal import Falha, ResultadoAtualizacao
from sonda.aplicacao.completar_canal import ResultadoCompletar
from sonda.aplicacao.gerar_relatorio_canal import ResultadoRelatorioCanal
from sonda.aplicacao.baixar_trafego import ResultadoTrafego
from sonda.aplicacao.ver_trafego import PainelTrafego
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.aplicacao.baixar_retencao import ResultadoRetencao
from sonda.aplicacao.escolher_video import SemDesempenhoGuardado
from sonda.aplicacao.ver_retencao import PainelRetencao
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.dominio.resumo_alcance import ResumoAlcance
from sonda.aplicacao.consultar_relatorios_alcance import ConsultaAlcance, SemJobDeAlcance
from sonda.dominio.relatorio_lote import RelatorioGerado
from sonda.infraestrutura.youtube.login import ClienteAusente, LoginAusente


@pytest.mark.parametrize("comando", SUBCOMANDOS)
def test_reconhece_cada_subcomando(comando: str) -> None:
    args = criar_parser().parse_args([comando])
    assert args.comando == comando


def test_sem_subcomando_mostra_erro() -> None:
    with pytest.raises(SystemExit) as saida:
        main([])
    assert saida.value.code == 2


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


class _RepositorioCandidatosFalso:
    def __init__(self) -> None:
        self.candidatos: list[Candidato] = []

    def carregar(self) -> list[Candidato]:
        return list(self.candidatos)

    def salvar(self, candidatos: list[Candidato]) -> None:
        self.candidatos = list(candidatos)


@pytest.fixture
def candidatos() -> _RepositorioCandidatosFalso:
    return _RepositorioCandidatosFalso()


@pytest.fixture
def repositorio() -> _RepositorioFalso:
    return _RepositorioFalso()


@pytest.fixture
def palavras() -> _RepositorioPalavrasFalso:
    return _RepositorioPalavrasFalso()


class _LeiturasFalsas:
    def __init__(self) -> None:
        self.guardada = None

    def carregar(self):
        return self.guardada

    def salvar(self, leitura) -> None:
        self.guardada = leitura


@pytest.fixture
def leituras() -> _LeiturasFalsas:
    return _LeiturasFalsas()


@pytest.fixture
def ambiente_falso(
    monkeypatch: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    palavras: _RepositorioPalavrasFalso,
    candidatos: _RepositorioCandidatosFalso,
    leituras: _LeiturasFalsas,
) -> pytest.MonkeyPatch:
    config = Configuracao(Limiares(3.0, 14, 10, 20), CotaConfig(100, 0.10))
    monkeypatch.setattr(composicao, "configuracao", lambda: config)
    monkeypatch.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa())
    monkeypatch.setattr(composicao, "fonte_de_canais", lambda: _FonteCanaisFalsa())
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: repositorio)
    monkeypatch.setattr(composicao, "repositorio_palavras", lambda: palavras)
    monkeypatch.setattr(composicao, "repositorio_candidatos", lambda: candidatos)
    monkeypatch.setattr(composicao, "repositorio_leitura_outliers", lambda: leituras)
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


def test_outliers_sem_canal_guarda_a_leitura_para_o_app(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    leituras: _LeiturasFalsas,
) -> None:
    repositorio.canais = [Canal("UCa", "Arquivo Proibido")]
    assert main(["outliers"]) == 0
    assert [o.video.id for o in leituras.guardada.outliers] == ["UCa0"]
    assert leituras.guardada.canais == [Canal("UCa", "Arquivo Proibido")]


def test_outliers_de_um_canal_avulso_nao_substitui_a_leitura_guardada(
    ambiente_falso: pytest.MonkeyPatch, leituras: _LeiturasFalsas
) -> None:
    assert main(["outliers", "--canal", "UCa"]) == 0
    assert leituras.guardada is None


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


def test_lista_adicionar_varios_de_uma_vez(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["lista", "adicionar", "UCx", "UCy"]) == 0
    assert capsys.readouterr().out.count("Adicionado:") == 2
    assert [canal.id for canal in repositorio.canais] == ["UCx", "UCy"]


def test_lista_adicionar_id_repetido_na_mesma_linha_vale_uma_vez(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["lista", "adicionar", "UCx", "UCx"]) == 0
    assert capsys.readouterr().out.count("Adicionado:") == 1
    assert [canal.id for canal in repositorio.canais] == ["UCx"]


def test_lista_adicionar_um_que_ja_esta_na_lista_nao_impede_os_outros(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCx", "Arquivo Proibido")]
    assert main(["lista", "adicionar", "UCx", "UCy"]) == 1
    saida = capsys.readouterr()
    assert "UCx" in saida.err and "já está na lista" in saida.err
    assert "UCy" in saida.out
    assert [canal.id for canal in repositorio.canais] == ["UCx", "UCy"]


def test_lista_adicionar_canal_que_a_api_nao_acha_nao_impede_os_outros(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class FonteSemUm:
        def canal(self, canal_id: str) -> Canal:
            if canal_id == "UCsumiu":
                raise CanalNaoEncontrado("Canal não encontrado na Data API: UCsumiu")
            return Canal(canal_id, "Arquivo Proibido")

    ambiente_falso.setattr(composicao, "fonte_de_canais", lambda: FonteSemUm())
    assert main(["lista", "adicionar", "UCx", "UCsumiu", "UCy"]) == 1
    assert "UCsumiu" in capsys.readouterr().err
    assert [canal.id for canal in repositorio.canais] == ["UCx", "UCy"]


def test_lista_remover_varios_de_uma_vez(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCx", "A"), Canal("UCy", "B"), Canal("UCz", "C")]
    assert main(["lista", "remover", "UCx", "UCz"]) == 0
    assert capsys.readouterr().out.count("Removido:") == 2
    assert [canal.id for canal in repositorio.canais] == ["UCy"]


def test_lista_remover_um_fora_da_lista_nao_impede_os_outros(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCx", "A"), Canal("UCy", "B")]
    assert main(["lista", "remover", "UCx", "UCq", "UCy"]) == 1
    saida = capsys.readouterr()
    assert "UCq" in saida.err and "não está na lista" in saida.err
    assert repositorio.canais == []


def test_lista_remover_id_repetido_na_mesma_linha_vale_uma_vez(
    ambiente_falso: pytest.MonkeyPatch,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repositorio.canais = [Canal("UCx", "A")]
    assert main(["lista", "remover", "UCx", "UCx"]) == 0
    assert capsys.readouterr().out.count("Removido:") == 1


@pytest.mark.parametrize("acao", ["adicionar", "remover"])
def test_lista_sem_nenhum_id_e_erro_de_uso(ambiente_falso: pytest.MonkeyPatch, acao: str) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["lista", acao])
    assert saida.value.code == 2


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


# --- sonda candidatos -------------------------------------------------------


def _candidato(canal_id: str, razao: float, decisao: Decisao = Decisao.PENDENTE) -> Candidato:
    return Candidato(
        canal=Canal(canal_id, f"Canal {canal_id}"),
        video_id=f"video-{canal_id}",
        video_titulo=f"Título de {canal_id}",
        razao=razao,
        termos=("lovecraft", "cthulhu"),
        decisao=decisao,
    )


def test_candidatos_vazio_explica_como_descobrir(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["candidatos"]) == 0
    assert "descobrir" in capsys.readouterr().out


def test_candidatos_mostra_a_decidir_pela_maior_razao_com_link_e_termos(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [
        _candidato("UCa", 3.0),
        _candidato("UCb", 8.5, Decisao.ADIADO),
        _candidato("UCc", 99.0, Decisao.REJEITADO),
    ]
    assert main(["candidatos"]) == 0
    saida = capsys.readouterr().out
    assert saida.index("UCb") < saida.index("UCa")
    assert "UCc" not in saida
    assert "8.5x" in saida
    assert "https://youtu.be/video-UCb" in saida
    assert "Título de UCb" in saida
    assert "lovecraft, cthulhu" in saida
    assert "adiado" in saida


def test_candidatos_aprovar_poe_o_canal_na_lista(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    assert main(["candidatos", "aprovar", "UCa"]) == 0
    assert "lista de acompanhamento" in capsys.readouterr().out
    assert candidatos.candidatos[0].decisao is Decisao.APROVADO
    assert repositorio.canais == [Canal("UCa", "Canal UCa")]


@pytest.mark.parametrize(
    ("acao", "decisao"), [("rejeitar", Decisao.REJEITADO), ("adiar", Decisao.ADIADO)]
)
def test_candidatos_rejeitar_e_adiar_so_registram_a_decisao(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
    acao: str,
    decisao: Decisao,
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    assert main(["candidatos", acao, "UCa"]) == 0
    assert "Canal UCa" in capsys.readouterr().out
    assert candidatos.candidatos[0].decisao is decisao
    assert repositorio.canais == []


def test_candidatos_decidir_canal_desconhecido_e_erro(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["candidatos", "aprovar", "UCx"]) == 1
    assert "UCx" in capsys.readouterr().err


def test_candidatos_aprovar_varios_de_uma_vez(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0), _candidato("UCb", 2.0), _candidato("UCc", 1.0)]
    assert main(["candidatos", "aprovar", "UCa", "UCc"]) == 0
    saida = capsys.readouterr().out
    assert "Canal UCa" in saida and "Canal UCc" in saida
    assert [c.decisao for c in candidatos.candidatos] == [
        Decisao.APROVADO,
        Decisao.PENDENTE,
        Decisao.APROVADO,
    ]
    assert repositorio.canais == [Canal("UCa", "Canal UCa"), Canal("UCc", "Canal UCc")]


def test_candidatos_id_repetido_na_mesma_linha_vale_uma_vez_so(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    assert main(["candidatos", "aprovar", "UCa", "UCa"]) == 0
    assert capsys.readouterr().out.count("Canal UCa") == 1
    assert repositorio.canais == [Canal("UCa", "Canal UCa")]


def test_candidatos_um_id_desconhecido_nao_impede_os_outros(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0), _candidato("UCb", 2.0)]
    assert main(["candidatos", "aprovar", "UCa", "UCx", "UCb", "UCy"]) == 1
    saida = capsys.readouterr()
    assert "Canal UCa" in saida.out and "Canal UCb" in saida.out
    assert "UCx" in saida.err and "UCy" in saida.err
    assert "UCa" not in saida.err
    assert [c.decisao for c in candidatos.candidatos] == [Decisao.APROVADO, Decisao.APROVADO]
    assert [canal.id for canal in repositorio.canais] == ["UCa", "UCb"]


def test_candidatos_sem_nenhum_id_e_erro_de_uso(ambiente_falso: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["candidatos", "aprovar"])
    assert saida.value.code == 2


def test_candidatos_a_fila_explica_a_diferenca_entre_aprovar_rejeitar_e_adiar(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    assert main(["candidatos"]) == 0
    saida = capsys.readouterr().out
    assert "aprovar" in saida and "entra na lista de acompanhamento" in saida
    assert "rejeitar" in saida and "para sempre" in saida
    assert "adiar" in saida and "decidir depois" in saida


@pytest.mark.parametrize(
    ("acao", "trecho"), [("rejeitar", "para sempre"), ("adiar", "decidir depois")]
)
def test_candidatos_cada_decisao_diz_na_mensagem_o_que_aconteceu(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
    acao: str,
    trecho: str,
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    assert main(["candidatos", acao, "UCa"]) == 0
    saida = capsys.readouterr().out
    assert trecho in saida
    assert "saiu da lista" not in saida


@pytest.mark.parametrize(
    ("acao", "decisao"), [("rejeitar", Decisao.REJEITADO), ("adiar", Decisao.ADIADO)]
)
def test_candidatos_rejeitar_ou_adiar_canal_aprovado_tira_da_lista_e_avisa(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
    acao: str,
    decisao: Decisao,
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0, Decisao.APROVADO)]
    repositorio.canais = [Canal("UCa", "Canal UCa"), Canal("UCz", "Z")]
    assert main(["candidatos", acao, "UCa"]) == 0
    assert "saiu da lista de acompanhamento" in capsys.readouterr().out
    assert candidatos.candidatos[0].decisao is decisao
    assert repositorio.canais == [Canal("UCz", "Z")]


def test_candidatos_aprovar_canal_que_ja_estava_na_lista_diz_isso(
    ambiente_falso: pytest.MonkeyPatch,
    candidatos: _RepositorioCandidatosFalso,
    repositorio: _RepositorioFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidatos.candidatos = [_candidato("UCa", 3.0)]
    repositorio.canais = [Canal("UCa", "Canal UCa")]
    assert main(["candidatos", "aprovar", "UCa"]) == 0
    assert "já estava na lista de acompanhamento" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("acao", "trecho"),
    [
        ("aprovar", "entra na lista de acompanhamento"),
        ("rejeitar", "para sempre"),
        ("adiar", "decidir depois"),
    ],
)
def test_candidatos_a_ajuda_de_cada_decisao_explica_o_que_ela_faz(
    ambiente_falso: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    acao: str,
    trecho: str,
) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["candidatos", acao, "--help"])
    assert saida.value.code == 0
    assert trecho in " ".join(capsys.readouterr().out.split())


# --- sonda descobrir ----------------------------------------------------------

AGORA_FIXA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)  # dia 29/11 no Pacífico
DIA_DA_COTA = date(2026, 11, 29)


class _FonteBuscaFalsa2:
    def __init__(self) -> None:
        self.buscas: list[tuple[str, Idioma, object]] = []

    def buscar(self, termo: str, idioma: Idioma, janela: object = None) -> list[Achado]:
        self.buscas.append((termo, idioma, janela))
        return [Achado("v1", "UCa")]


class _FonteCandidatosFalsa:
    def __init__(self) -> None:
        self.inscritos: int | None = 1000

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        if "v1" not in ids:
            return []
        return [
            Video(
                id="v1",
                canal_id="UCa",
                views=5000,
                publicado_em=AGORA_FIXA - timedelta(days=60),
                tipo=TipoVideo.LONGO,
                titulo="O Rei de Amarelo",
                canal_nome="Arquivo Proibido",
            )
        ]

    def inscritos_dos_canais(self, canal_ids: Sequence[str]) -> dict[str, int | None]:
        return {canal_id: self.inscritos for canal_id in canal_ids}


class _RegistroConsumoFalso:
    def __init__(self) -> None:
        self.usadas: dict[date, int] = {}

    def buscas_do_dia(self, dia: date) -> int:
        return self.usadas.get(dia, 0)

    def somar_buscas(self, dia: date, quantidade: int) -> None:
        self.usadas[dia] = self.usadas.get(dia, 0) + quantidade


class _Descoberta:
    def __init__(self) -> None:
        self.busca = _FonteBuscaFalsa2()
        self.candidatos_fonte = _FonteCandidatosFalsa()
        self.registro = _RegistroConsumoFalso()


@pytest.fixture
def descoberta(
    ambiente_falso: pytest.MonkeyPatch, palavras: _RepositorioPalavrasFalso
) -> _Descoberta:
    palavras.palavras = [Palavra("lovecraft", Idioma.PT), Palavra("cosmic horror", Idioma.EN)]
    ambiente = _Descoberta()
    ambiente_falso.setattr(composicao, "fonte_de_busca", lambda: ambiente.busca)
    ambiente_falso.setattr(composicao, "fonte_de_candidatos", lambda: ambiente.candidatos_fonte)
    ambiente_falso.setattr(composicao, "registro_consumo", lambda: ambiente.registro)
    ambiente_falso.setattr(composicao, "agora", lambda: AGORA_FIXA)
    return ambiente


def _responder(ambiente_falso: pytest.MonkeyPatch, resposta: str) -> None:
    ambiente_falso.setattr("builtins.input", lambda _prompt="": resposta)


def test_descobrir_sem_palavras_explica_como_cadastrar(
    descoberta: _Descoberta,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    palavras.palavras = []
    assert main(["descobrir", "--sim"]) == 1
    assert "palavras adicionar" in capsys.readouterr().err
    assert descoberta.busca.buscas == []


def test_descobrir_mostra_a_estimativa_antes_e_os_candidatos_depois(
    descoberta: _Descoberta,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "6", "--sim"]) == 0
    saida = capsys.readouterr().out
    assert saida.index("2 buscas") < saida.index("Arquivo Proibido")
    assert "Hoje restam 90" in saida
    assert "https://youtu.be/v1" in saida
    assert "candidatos aprovar" in saida
    assert len(descoberta.busca.buscas) == 2
    assert [c.canal.id for c in candidatos.candidatos] == ["UCa"]


@pytest.mark.parametrize("resposta", ["s", "S", "sim", " Sim "])
def test_descobrir_pergunta_e_roda_com_resposta_sim(
    descoberta: _Descoberta, ambiente_falso: pytest.MonkeyPatch, resposta: str
) -> None:
    _responder(ambiente_falso, resposta)
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3"]) == 0
    assert len(descoberta.busca.buscas) == 1


@pytest.mark.parametrize("resposta", ["", "n", "nao", "talvez"])
def test_qualquer_outra_resposta_cancela_sem_buscar(
    descoberta: _Descoberta,
    ambiente_falso: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    resposta: str,
) -> None:
    _responder(ambiente_falso, resposta)
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3"]) == 0
    assert "Nenhuma busca foi feita" in capsys.readouterr().out
    assert descoberta.busca.buscas == []


def test_sem_terminal_para_responder_cancela(
    descoberta: _Descoberta, ambiente_falso: pytest.MonkeyPatch
) -> None:
    def sem_entrada(_prompt: str = "") -> str:
        raise EOFError

    ambiente_falso.setattr("builtins.input", sem_entrada)
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3"]) == 0
    assert descoberta.busca.buscas == []


def test_conta_acima_do_saldo_recusa_sem_perguntar_nem_buscar(
    descoberta: _Descoberta,
    ambiente_falso: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def nao_deveria_perguntar(_prompt: str = "") -> str:
        raise AssertionError("não deveria perguntar")

    ambiente_falso.setattr("builtins.input", nao_deveria_perguntar)
    descoberta.registro.usadas[DIA_DA_COTA] = 85
    assert main(["descobrir"]) == 1
    erro = capsys.readouterr().err
    assert "gastaria 16 buscas" in erro
    assert "restam 5" in erro
    assert descoberta.busca.buscas == []


def test_descobrir_usa_o_saldo_real_do_dia_e_a_margem(
    descoberta: _Descoberta, capsys: pytest.CaptureFixture[str]
) -> None:
    descoberta.registro.usadas[DIA_DA_COTA] = 30
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3", "--sim"]) == 0
    assert "Hoje restam 60 (limite 100, margem de segurança de 10%)" in capsys.readouterr().out


def test_palavra_filtra_pela_palavra_cadastrada_ignorando_a_caixa(
    descoberta: _Descoberta,
) -> None:
    assert main(["descobrir", "--palavra", "LOVECRAFT", "--ultimos-meses", "3", "--sim"]) == 0
    assert [busca[0] for busca in descoberta.busca.buscas] == ["lovecraft"]


def test_idioma_filtra_as_palavras(descoberta: _Descoberta) -> None:
    assert main(["descobrir", "--idioma", "en", "--ultimos-meses", "3", "--sim"]) == 0
    assert [(busca[0], busca[1]) for busca in descoberta.busca.buscas] == [
        ("cosmic horror", Idioma.EN)
    ]


def test_palavra_nao_cadastrada_e_erro(
    descoberta: _Descoberta, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["descobrir", "--palavra", "cthulhu", "--sim"]) == 1
    assert "cthulhu" in capsys.readouterr().err
    assert descoberta.busca.buscas == []


@pytest.mark.parametrize("opcao", ["--ultimos-meses", "--janela-meses", "--minimo-termos"])
def test_numeros_do_descobrir_precisam_ser_positivos(
    descoberta: _Descoberta, opcao: str
) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["descobrir", opcao, "0"])
    assert saida.value.code == 2


def test_descobrir_lista_os_canais_sem_inscritos_visiveis(
    descoberta: _Descoberta,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    descoberta.candidatos_fonte.inscritos = None
    assert main(["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3", "--sim"]) == 0
    saida = capsys.readouterr().out
    assert "sem inscritos visíveis" in saida
    assert "Arquivo Proibido" in saida
    assert candidatos.candidatos == []


def test_minimo_de_termos_corta_quem_apareceu_em_um_termo_so(
    descoberta: _Descoberta,
    candidatos: _RepositorioCandidatosFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = ["descobrir", "--palavra", "lovecraft", "--ultimos-meses", "3", "--minimo-termos", "2"]
    assert main([*args, "--sim"]) == 0
    assert "Nenhum candidato novo" in capsys.readouterr().out
    assert candidatos.candidatos == []


# --- sonda relatorio --------------------------------------------------------


@pytest.fixture
def pasta_de_relatorios(
    ambiente_falso: pytest.MonkeyPatch, tmp_path: Path
) -> Path:
    pasta = tmp_path / "relatorios"
    ambiente_falso.setattr(
        composicao, "gravador_de_relatorios", lambda: GravadorRelatoriosArquivos(pasta)
    )
    ambiente_falso.setattr(composicao, "agora", lambda: AGORA_FIXA)
    return pasta


def test_relatorio_sem_canais_e_com_lista_vazia_explica_como_adicionar(
    pasta_de_relatorios: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["relatorio"]) == 1
    assert "lista adicionar" in capsys.readouterr().err
    assert not pasta_de_relatorios.exists()


def test_relatorio_grava_md_e_csv_e_mostra_os_caminhos(
    pasta_de_relatorios: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["relatorio", "--canal", "UCa"]) == 0
    saida = capsys.readouterr().out
    arquivos = sorted(pasta_de_relatorios.iterdir())
    assert [arquivo.suffix for arquivo in arquivos] == [".csv", ".md"]
    assert all(str(arquivo) in saida for arquivo in arquivos)
    assert "1 outlier" in saida
    md = next(arquivo for arquivo in arquivos if arquivo.suffix == ".md")
    assert "https://youtu.be/UCa0" in md.read_text(encoding="utf-8")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{4}_outliers\.md", md.name)


def test_relatorio_da_lista_guarda_a_leitura_e_de_canal_avulso_nao(
    pasta_de_relatorios: Path, repositorio: _RepositorioFalso, leituras: _LeiturasFalsas
) -> None:
    assert main(["relatorio", "--canal", "UCa"]) == 0
    assert leituras.guardada is None

    repositorio.canais = [Canal("UCa", "Arquivo Proibido")]
    assert main(["relatorio"]) == 0
    assert len(leituras.guardada.outliers) == 1


def test_relatorio_sem_canal_usa_a_lista_com_o_nome_dos_canais(
    pasta_de_relatorios: Path, repositorio: _RepositorioFalso
) -> None:
    repositorio.canais = [Canal("UCa", "Arquivo Proibido")]
    assert main(["relatorio"]) == 0
    md = next(arquivo for arquivo in pasta_de_relatorios.iterdir() if arquivo.suffix == ".md")
    assert "- Arquivo Proibido (UCa)" in md.read_text(encoding="utf-8")


def test_relatorio_sem_outlier_gera_o_arquivo_e_avisa(
    pasta_de_relatorios: Path,
    ambiente_falso: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ambiente_falso.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa(1000))
    assert main(["relatorio", "--canal", "UCa"]) == 0
    assert "Nenhum outlier" in capsys.readouterr().out
    assert len(list(pasta_de_relatorios.iterdir())) == 2


def test_relatorio_com_erro_esperado_vira_mensagem_e_nao_grava(
    pasta_de_relatorios: Path,
    ambiente_falso: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    erro = CanalNaoEncontrado("Canal não encontrado na Data API: UCsumiu")
    ambiente_falso.setattr(composicao, "fonte_de_videos", lambda: _FonteFalsa(erro=erro))
    assert main(["relatorio", "--canal", "UCsumiu"]) == 1
    assert "UCsumiu" in capsys.readouterr().err
    assert not pasta_de_relatorios.exists()


# --- sonda palavras sugerir ---------------------------------------------------

TITULOS_DOS_DESTAQUES = [
    "Ranking dos melhores contos de terror cósmico",
    "Ranking dos piores filmes de terror cósmico",
]


class _FonteComDestaques:
    """Canal com 10 vídeos comuns e um destaque (9 vezes as views) para cada título."""

    def __init__(self, titulos: list[str]) -> None:
        self._titulos = titulos

    def videos_do_canal(self, canal_id: str) -> Sequence[Video]:
        def video(id: str, titulo: str, views: int) -> Video:
            return Video(
                id=id,
                canal_id=canal_id,
                views=views,
                publicado_em=AGORA_FIXA - timedelta(days=60),
                tipo=TipoVideo.LONGO,
                titulo=titulo,
                canal_nome="Arquivo Proibido",
            )

        comuns = [video(f"base{i}", f"Assunto {i}", 1000) for i in range(10)]
        destaques = [video(f"top{i}", t, 9000) for i, t in enumerate(self._titulos)]
        return comuns + destaques


@pytest.fixture
def ambiente_de_sugestoes(
    ambiente_falso: pytest.MonkeyPatch, repositorio: _RepositorioFalso
) -> pytest.MonkeyPatch:
    repositorio.canais = [Canal("UCa", "Arquivo Proibido")]
    ambiente_falso.setattr(composicao, "agora", lambda: AGORA_FIXA)
    ambiente_falso.setattr(
        composicao, "fonte_de_videos", lambda: _FonteComDestaques(TITULOS_DOS_DESTAQUES)
    )
    return ambiente_falso


def test_sugerir_com_lista_vazia_explica_como_adicionar(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["palavras", "sugerir"]) == 1
    assert "lista adicionar" in capsys.readouterr().err


def test_sugerir_mostra_a_lista_numerada_com_idioma_e_contagem(
    ambiente_de_sugestoes: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _responder(ambiente_de_sugestoes, "")
    assert main(["palavras", "sugerir"]) == 0
    saida = capsys.readouterr().out
    assert "1. terror cósmico" in saida
    assert "2. ranking" in saida
    assert "[pt]" in saida
    assert "2 títulos" in saida


def test_sugerir_cadastra_os_numeros_escolhidos(
    ambiente_de_sugestoes: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _responder(ambiente_de_sugestoes, "2")
    assert main(["palavras", "sugerir"]) == 0
    assert palavras.palavras == [Palavra("ranking", Idioma.PT)]
    assert "Cadastrada: [pt] ranking" in capsys.readouterr().out


@pytest.mark.parametrize("resposta", ["1 2", "1,2", " 1 , 2 "])
def test_sugerir_aceita_varios_numeros_separados_por_espaco_ou_virgula(
    ambiente_de_sugestoes: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    resposta: str,
) -> None:
    _responder(ambiente_de_sugestoes, resposta)
    assert main(["palavras", "sugerir"]) == 0
    assert [p.termo for p in palavras.palavras] == ["terror cósmico", "ranking"]


def test_sugerir_enter_sem_numero_nao_cadastra_nada(
    ambiente_de_sugestoes: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _responder(ambiente_de_sugestoes, "")
    assert main(["palavras", "sugerir"]) == 0
    assert palavras.palavras == []
    assert "Nada foi cadastrado" in capsys.readouterr().out


def test_sugerir_sem_terminal_para_responder_nao_cadastra_nada(
    ambiente_de_sugestoes: pytest.MonkeyPatch, palavras: _RepositorioPalavrasFalso
) -> None:
    def sem_entrada(_prompt: str = "") -> str:
        raise EOFError

    ambiente_de_sugestoes.setattr("builtins.input", sem_entrada)
    assert main(["palavras", "sugerir"]) == 0
    assert palavras.palavras == []


def test_sugerir_avisa_dos_numeros_invalidos_e_cadastra_os_validos(
    ambiente_de_sugestoes: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _responder(ambiente_de_sugestoes, "2 9 abc")
    assert main(["palavras", "sugerir"]) == 0
    saida = capsys.readouterr().out
    assert [p.termo for p in palavras.palavras] == ["ranking"]
    assert "Ignorados" in saida and "9" in saida and "abc" in saida


def test_sugerir_nao_repete_palavra_ja_cadastrada(
    ambiente_de_sugestoes: pytest.MonkeyPatch,
    palavras: _RepositorioPalavrasFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    palavras.palavras = [Palavra("ranking", Idioma.PT)]
    _responder(ambiente_de_sugestoes, "")
    assert main(["palavras", "sugerir"]) == 0
    saida = capsys.readouterr().out
    assert "terror cósmico" in saida
    assert "2. ranking" not in saida


def test_sugerir_sem_sugestao_avisa_e_nao_pergunta(
    ambiente_de_sugestoes: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def nao_deveria_perguntar(_prompt: str = "") -> str:
        raise AssertionError("não deveria perguntar")

    ambiente_de_sugestoes.setattr(
        composicao, "fonte_de_videos", lambda: _FonteComDestaques(["Um título só"])
    )
    ambiente_de_sugestoes.setattr("builtins.input", nao_deveria_perguntar)
    assert main(["palavras", "sugerir"]) == 0
    assert "Nenhuma sugestão" in capsys.readouterr().out


def test_sugerir_minimo_de_titulos_e_ajustavel(
    ambiente_de_sugestoes: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _responder(ambiente_de_sugestoes, "")
    assert main(["palavras", "sugerir", "--minimo-titulos", "3"]) == 0
    assert "Nenhuma sugestão" in capsys.readouterr().out


@pytest.mark.parametrize("opcao", ["--minimo-titulos", "--maximo"])
def test_sugerir_numeros_precisam_ser_positivos(
    ambiente_de_sugestoes: pytest.MonkeyPatch, opcao: str
) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["palavras", "sugerir", opcao, "0"])
    assert saida.value.code == 2


# --- sonda configurar login -----------------------------------------------


def test_configurar_login_faz_o_login_e_avisa_do_prazo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    chamadas: list[str] = []
    monkeypatch.setattr(composicao, "fazer_login", lambda: chamadas.append("login"))

    assert main(["configurar", "login"]) == 0

    saida = capsys.readouterr().out
    assert chamadas == ["login"]
    assert "Login feito" in saida
    assert "7 dias" in saida


def test_configurar_login_sem_o_json_do_cliente_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def falhar() -> None:
        raise ClienteAusente("Falta o arquivo client_secret*.json em config/segredos.")

    monkeypatch.setattr(composicao, "fazer_login", falhar)

    assert main(["configurar", "login"]) == 1
    assert "client_secret" in capsys.readouterr().err


class _AjustesFalsos:
    def __init__(self) -> None:
        self.valores: dict[str, str] = {}

    def ler(self, chave: str) -> str | None:
        return self.valores.get(chave)

    def gravar(self, chave: str, valor: str) -> None:
        self.valores[chave] = valor

    def apagar(self, chave: str) -> None:
        self.valores.pop(chave, None)


@pytest.fixture
def ajustes(monkeypatch: pytest.MonkeyPatch) -> _AjustesFalsos:
    falsos = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: falsos)
    return falsos


def test_configurar_poucos_dados_sem_valor_mostra_o_atual_e_o_padrao(
    ajustes: _AjustesFalsos, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["configurar", "poucos-dados"]) == 0

    saida = capsys.readouterr().out
    assert "100 impressões" in saida and "padrão" in saida


def test_configurar_poucos_dados_com_valor_grava_e_confirma(
    ajustes: _AjustesFalsos, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["configurar", "poucos-dados", "250"]) == 0

    assert "250" in capsys.readouterr().out
    assert composicao.limite_poucos_dados() == 250


def test_configurar_poucos_dados_mostra_o_valor_escolhido_sem_dizer_padrao(
    ajustes: _AjustesFalsos, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["configurar", "poucos-dados", "250"])
    capsys.readouterr()

    main(["configurar", "poucos-dados"])

    saida = capsys.readouterr().out
    assert "250 impressões" in saida and "ajustado por você" in saida
    assert "valor padrão" not in saida
    assert "--padrao" in saida  # diz como voltar ao de fábrica


def test_configurar_poucos_dados_padrao_restaura(
    ajustes: _AjustesFalsos, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["configurar", "poucos-dados", "250"])
    capsys.readouterr()

    assert main(["configurar", "poucos-dados", "--padrao"]) == 0

    assert composicao.limite_poucos_dados() == 100
    assert "100" in capsys.readouterr().out


def test_configurar_poucos_dados_zero_e_recusado_em_portugues(
    ajustes: _AjustesFalsos, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["configurar", "poucos-dados", "0"]) == 1

    assert "pelo menos 1" in capsys.readouterr().err
    assert composicao.limite_poucos_dados() == 100


def test_configurar_poucos_dados_valor_e_padrao_juntos_e_recusado(
    ajustes: _AjustesFalsos,
) -> None:
    with pytest.raises(SystemExit) as saida:
        main(["configurar", "poucos-dados", "250", "--padrao"])

    assert saida.value.code == 2


def test_configurar_sem_acao_com_tudo_pronto_mostra_o_estado_e_sai_com_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        composicao,
        "estado_da_configuracao",
        lambda: EstadoConfiguracao(chave=True, clientes=1, login=True),
    )

    assert main(["configurar"]) == 0

    saida = capsys.readouterr().out
    assert "[ok] Chave da Data API" in saida
    assert "[ok] Client OAuth" in saida
    assert "[ok] Login do canal" in saida
    assert "7 dias" in saida
    assert "falta" not in saida


def test_configurar_sem_acao_diz_o_que_falta_e_sai_com_um(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        composicao,
        "estado_da_configuracao",
        lambda: EstadoConfiguracao(chave=False, clientes=0, login=False),
    )

    assert main(["configurar"]) == 1

    saida = capsys.readouterr().out
    assert "[falta] Chave da Data API" in saida
    assert "[falta] Client OAuth" in saida
    assert "client_secret" in saida
    assert "[falta] Login do canal" in saida
    assert "configurar login" in saida


def test_configurar_sem_acao_avisa_quando_ha_mais_de_um_client(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        composicao,
        "estado_da_configuracao",
        lambda: EstadoConfiguracao(chave=True, clientes=2, login=True),
    )

    assert main(["configurar"]) == 1

    saida = capsys.readouterr().out
    assert "[falta] Client OAuth" in saida
    assert "mais de um" in saida


def test_configurar_sem_acao_nao_imprime_segredo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        composicao,
        "estado_da_configuracao",
        lambda: EstadoConfiguracao(chave=True, clientes=1, login=True),
    )

    main(["configurar"])

    saida = capsys.readouterr().out
    assert "AIza" not in saida
    assert "refresh_token" not in saida


# --- sonda canal ativar-ctr -----------------------------------------------


def test_canal_ativar_ctr_cria_o_job_e_avisa_do_prazo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(composicao, "gerenciador_de_jobs", lambda: object())
    monkeypatch.setattr(
        "sonda.apresentacao.cli.ativar_relatorio_de_alcance",
        lambda jobs: ResultadoAtivacao(job_id="job-1", criado=True),
    )

    assert main(["canal", "ativar-ctr"]) == 0

    saida = capsys.readouterr().out
    assert "ativado" in saida
    assert "24 horas" in saida


def test_canal_ativar_ctr_com_job_existente_diz_que_ja_estava(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(composicao, "gerenciador_de_jobs", lambda: object())
    monkeypatch.setattr(
        "sonda.apresentacao.cli.ativar_relatorio_de_alcance",
        lambda jobs: ResultadoAtivacao(job_id="job-1", criado=False),
    )

    assert main(["canal", "ativar-ctr"]) == 0
    assert "já estava ativado" in capsys.readouterr().out


def test_canal_ativar_ctr_sem_login_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def sem_login() -> None:
        raise LoginAusente("Ainda não há login do canal. Rode: ... configurar login")

    monkeypatch.setattr(composicao, "gerenciador_de_jobs", sem_login)

    assert main(["canal", "ativar-ctr"]) == 1
    assert "configurar login" in capsys.readouterr().err


def test_canal_sem_acao_mostra_as_acoes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["canal"]) == 1
    assert "canal ativar-ctr" in capsys.readouterr().err


# --- sonda canal baixar-ctr -----------------------------------------------


def _baixar(monkeypatch: pytest.MonkeyPatch, resultado: ResultadoDownload | Exception) -> None:
    def baixar(jobs: object, fonte: object, repositorio: object) -> ResultadoDownload:
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    monkeypatch.setattr(composicao, "relatorios_em_lote", lambda: object())
    monkeypatch.setattr(composicao, "repositorio_alcance", lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.baixar_alcance", baixar)


def test_canal_baixar_ctr_conta_o_que_veio_e_o_que_ja_estava(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar(monkeypatch, ResultadoDownload(dias_novos=30, dias_ja_guardados=1, linhas_novas=120))

    assert main(["canal", "baixar-ctr"]) == 0

    saida = capsys.readouterr().out
    assert "30 dias novos" in saida
    assert "120 linhas" in saida
    assert "1 já estava guardado" in saida


def test_canal_baixar_ctr_com_tudo_guardado_diz_que_nao_ha_novidade(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar(monkeypatch, ResultadoDownload(dias_novos=0, dias_ja_guardados=31, linhas_novas=0))

    assert main(["canal", "baixar-ctr"]) == 0

    assert "Nada novo" in capsys.readouterr().out


def test_canal_baixar_ctr_sem_job_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar(monkeypatch, SemJobDeAlcance("Ainda não há job. Rode: ... canal ativar-ctr"))

    assert main(["canal", "baixar-ctr"]) == 1
    assert "canal ativar-ctr" in capsys.readouterr().err


def test_canal_sem_acao_tambem_cita_o_baixar_ctr(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["canal"]) == 1
    assert "canal baixar-ctr" in capsys.readouterr().err


# --- sonda canal ver-alcance ----------------------------------------------


def _painel(
    videos: list[VideoComAlcance],
    titulos_disponiveis: bool = True,
    inicio: date = date(2026, 11, 6),
    primeiro_dia_com_impressoes: date | None = date(2026, 11, 6),
) -> PainelAlcance:
    return PainelAlcance(
        inicio, date(2026, 12, 3), videos, titulos_disponiveis, primeiro_dia_com_impressoes
    )


LIMITES_RECEBIDOS: list[int] = []  # o limite de poucos dados que a CLI passou ao caso de uso


def _alcance(
    monkeypatch: pytest.MonkeyPatch, resultado: PainelAlcance | Exception
) -> list[int]:
    """Troca o caso de uso por um falso; devolve a lista onde fica o `dias` recebido."""
    recebidos: list[int] = []
    LIMITES_RECEBIDOS.clear()

    def ver(
        repositorio: object, fonte: object, dias: int, limite_poucos_dados: int
    ) -> PainelAlcance:
        recebidos.append(dias)
        LIMITES_RECEBIDOS.append(limite_poucos_dados)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def montaria_antecipada() -> object:
        raise AssertionError("ver-alcance não pode ler a chave antes de precisar dos títulos")

    monkeypatch.setattr(composicao, "repositorio_alcance", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_titulos", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", montaria_antecipada)
    monkeypatch.setattr("sonda.apresentacao.cli.ver_alcance", ver)
    return recebidos


def _video(titulo: str, impressoes: int, cliques: int) -> VideoComAlcance:
    ctr = cliques / impressoes if impressoes else 0.0
    return VideoComAlcance(titulo, ResumoAlcance("id", impressoes, cliques, ctr))


def test_canal_ver_alcance_mostra_periodo_titulo_e_numeros_em_portugues(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("O Chamado de Cthulhu", 4123, 88)]))

    assert main(["canal", "ver-alcance"]) == 0

    saida = capsys.readouterr().out
    assert "06/11/2026 a 03/12/2026" in saida
    assert "28 dias" in saida
    assert "O Chamado de Cthulhu" in saida
    assert "4.123" in saida
    assert "2,1%" in saida


def test_canal_ver_alcance_mostra_os_dias_realmente_cobertos_e_avisa_quando_pediu_mais(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    painel = _painel([_video("a", 500, 5)], inicio=date(2026, 11, 3), primeiro_dia_com_impressoes=None)
    _alcance(monkeypatch, painel)

    assert main(["canal", "ver-alcance", "--dias", "90"]) == 0

    saida = capsys.readouterr().out
    assert "03/11/2026 a 03/12/2026 (31 dias" in saida
    assert "Você pediu 90 dias, mas só há 31 guardados" in saida
    assert "90 dias;" not in saida


def test_canal_ver_alcance_nao_avisa_quando_tem_todos_os_dias_pedidos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("a", 500, 5)]))  # 06/11 a 03/12 = 28 dias

    main(["canal", "ver-alcance"])

    assert "Você pediu" not in capsys.readouterr().out


def test_canal_ver_alcance_diz_desde_quando_houve_impressoes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    painel = _painel([_video("a", 500, 5)], primeiro_dia_com_impressoes=date(2026, 11, 25))
    _alcance(monkeypatch, painel)

    main(["canal", "ver-alcance"])

    saida = capsys.readouterr().out
    assert "Impressões registradas desde 25/11/2026 (9 dias)" in saida


def test_canal_ver_alcance_nao_repete_o_desde_quando_as_impressoes_cobrem_o_periodo_todo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("a", 500, 5)]))  # primeiro dia = início do período

    main(["canal", "ver-alcance"])

    assert "Impressões registradas desde" not in capsys.readouterr().out


def test_canal_ver_alcance_marca_poucos_dados_com_nota_de_rodape(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("Vídeo grande", 5000, 100), _video("Vídeo novo", 19, 0)]))

    assert main(["canal", "ver-alcance"]) == 0

    linhas = capsys.readouterr().out.splitlines()
    assert not any("Vídeo grande" in l and "*" in l for l in linhas)
    assert any("Vídeo novo" in l and "*" in l for l in linhas)
    assert any("100 impressões" in l for l in linhas)


def test_canal_ver_alcance_passa_o_limite_escolhido_e_o_rodape_o_cita(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(composicao, "limite_poucos_dados", lambda: 250)
    pouco = VideoComAlcance("Vídeo novo", ResumoAlcance("id", 40, 1, 0.025, limite_poucos_dados=250))
    _alcance(monkeypatch, _painel([pouco]))

    main(["canal", "ver-alcance"])

    assert LIMITES_RECEBIDOS == [250]
    assert "Menos de 250 impressões" in capsys.readouterr().out


def test_canal_ver_alcance_sem_rodape_quando_nenhum_video_tem_poucos_dados(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("Vídeo grande", 5000, 100)]))

    main(["canal", "ver-alcance"])

    assert "100 impressões" not in capsys.readouterr().out


def test_canal_ver_alcance_avisa_quando_os_titulos_nao_vieram(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("a1b2c3", 500, 5)], titulos_disponiveis=False))

    assert main(["canal", "ver-alcance"]) == 0

    assert "títulos" in capsys.readouterr().out


def test_canal_ver_alcance_corta_titulo_muito_longo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([_video("Título " * 20, 500, 5)]))

    main(["canal", "ver-alcance"])

    assert "…" in capsys.readouterr().out


def test_canal_ver_alcance_passa_o_numero_de_dias_pedido(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recebidos = _alcance(monkeypatch, _painel([_video("a", 500, 5)]))

    main(["canal", "ver-alcance"])
    main(["canal", "ver-alcance", "--dias", "7"])

    assert recebidos == [28, 7]


def test_canal_ver_alcance_sem_video_na_janela_explica(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, _painel([]))

    assert main(["canal", "ver-alcance"]) == 0

    assert "Nenhum vídeo teve impressões" in capsys.readouterr().out


def test_canal_ver_alcance_sem_dados_manda_baixar_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _alcance(monkeypatch, SemAlcanceGuardado("Ainda não há dados. Rode: ... canal baixar-ctr"))

    assert main(["canal", "ver-alcance"]) == 1
    assert "canal baixar-ctr" in capsys.readouterr().err


# --- sonda canal ver-ctr --------------------------------------------------


def _consulta(monkeypatch: pytest.MonkeyPatch, resultado: ConsultaAlcance | Exception) -> None:
    def consultar(jobs: object) -> ConsultaAlcance:
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    monkeypatch.setattr(composicao, "gerenciador_de_jobs", lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.consultar_relatorios_de_alcance", consultar)


def test_canal_ver_ctr_sem_relatorio_diz_que_ainda_nao_saiu(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _consulta(monkeypatch, ConsultaAlcance(job_id="job-1", relatorios=[]))

    assert main(["canal", "ver-ctr"]) == 0

    assert "Ainda não saiu nenhum relatório" in capsys.readouterr().out


def test_canal_ver_ctr_lista_periodo_e_quantidade(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    relatorio = RelatorioGerado(
        inicio=datetime(2026, 12, 2, 8, tzinfo=UTC),
        fim=datetime(2026, 12, 3, 8, tzinfo=UTC),
        pronto_em=datetime(2026, 12, 3, 20, 15, tzinfo=UTC),
    )
    _consulta(monkeypatch, ConsultaAlcance(job_id="job-1", relatorios=[relatorio, relatorio]))

    assert main(["canal", "ver-ctr"]) == 0

    saida = capsys.readouterr().out
    assert "2 relatórios" in saida
    assert "02/12/2026" in saida
    assert "03/12/2026" in saida


def test_falha_de_certificado_vira_mensagem_clara_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _consulta(monkeypatch, ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED"))

    assert main(["canal", "ver-ctr"]) == 1

    erro = capsys.readouterr().err
    assert "certificado" in erro
    assert "outra rede" in erro
    assert "Traceback" not in erro


def test_erro_que_nao_e_de_rede_continua_aparecendo_com_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _consulta(monkeypatch, ZeroDivisionError("bug de verdade"))

    with pytest.raises(ZeroDivisionError):
        main(["canal", "ver-ctr"])


def test_canal_ver_ctr_sem_job_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _consulta(monkeypatch, SemJobDeAlcance("Ainda não há job. Rode: ... canal ativar-ctr"))

    assert main(["canal", "ver-ctr"]) == 1
    assert "canal ativar-ctr" in capsys.readouterr().err


# --- sonda canal baixar-desempenho ----------------------------------------


def _baixar_desempenho(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoDesempenho | Exception
) -> list[int]:
    recebidos: list[int] = []

    def baixar(alcance: object, fonte: object, repositorio: object, dias: int) -> ResultadoDesempenho:
        recebidos.append(dias)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    monkeypatch.setattr(composicao, "repositorio_alcance", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_desempenho", lambda: object())
    monkeypatch.setattr(composicao, "repositorio_desempenho", lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.baixar_desempenho", baixar)
    return recebidos


def test_canal_baixar_desempenho_conta_os_videos_e_diz_o_periodo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _baixar_desempenho(
        monkeypatch, ResultadoDesempenho(date(2026, 11, 6), date(2026, 12, 3), 4)
    )

    assert main(["canal", "baixar-desempenho"]) == 0

    saida = capsys.readouterr().out
    assert "4 vídeos" in saida
    assert "06/11/2026 a 03/12/2026" in saida
    assert recebidos == [28]


def test_canal_baixar_desempenho_aceita_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _baixar_desempenho(
        monkeypatch, ResultadoDesempenho(date(2026, 11, 27), date(2026, 12, 3), 1)
    )

    assert main(["canal", "baixar-desempenho", "--dias", "7"]) == 0
    assert recebidos == [7]


def test_canal_baixar_desempenho_sem_nenhum_video_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_desempenho(monkeypatch, ResultadoDesempenho(date(2026, 11, 6), date(2026, 12, 3), 0))

    assert main(["canal", "baixar-desempenho"]) == 0
    assert "Nenhum vídeo teve views" in capsys.readouterr().out


def test_canal_baixar_desempenho_sem_alcance_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_desempenho(monkeypatch, SemAlcanceGuardado("Rode: ... canal baixar-ctr"))

    assert main(["canal", "baixar-desempenho"]) == 1
    assert "canal baixar-ctr" in capsys.readouterr().err


# --- sonda canal ver-funil ------------------------------------------------


def _funil(
    monkeypatch: pytest.MonkeyPatch, resultado: PainelFunil | Exception
) -> list[int]:
    recebidos: list[int] = []
    LIMITES_RECEBIDOS.clear()

    def ver(
        alcance: object, desempenho: object, fonte: object, dias: int, limite_poucos_dados: int
    ) -> PainelFunil:
        recebidos.append(dias)
        LIMITES_RECEBIDOS.append(limite_poucos_dados)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def montaria_antecipada() -> object:
        raise AssertionError("ver-funil não pode ler a chave antes de precisar dos títulos")

    monkeypatch.setattr(composicao, "repositorio_alcance", lambda: object())
    monkeypatch.setattr(composicao, "repositorio_desempenho", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_titulos", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", montaria_antecipada)
    monkeypatch.setattr("sonda.apresentacao.cli.ver_funil", ver)
    return recebidos


def _painel_funil(
    videos: list[VideoNoFunil],
    desempenho_baixado: bool = True,
    titulos_disponiveis: bool = True,
    inicio: date = date(2026, 11, 6),
) -> PainelFunil:
    return PainelFunil(
        inicio, date(2026, 12, 3), videos, titulos_disponiveis, desempenho_baixado, inicio
    )


def _no_funil(
    titulo: str = "O Chamado de Cthulhu",
    alcance: ResumoAlcance | None = ResumoAlcance("id", 4123, 88, 88 / 4123),
    desempenho: DesempenhoVideo | None = DesempenhoVideo("id", 1234, 600, 125.0, 43.4, 7),
) -> VideoNoFunil:
    return VideoNoFunil(titulo, alcance, desempenho)


def test_canal_ver_funil_mostra_o_funil_inteiro_em_portugues(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _funil(monkeypatch, _painel_funil([_no_funil()]))

    assert main(["canal", "ver-funil"]) == 0

    saida = capsys.readouterr().out
    assert "06/11/2026 a 03/12/2026" in saida
    assert "O Chamado de Cthulhu" in saida
    assert "4.123" in saida  # impressões
    assert "2,1%" in saida  # CTR
    assert "1.234" in saida  # views
    assert "2:05" in saida  # duração média (125 s)
    assert "43%" in saida  # % média assistida
    assert recebidos == [28]


def test_canal_ver_funil_aceita_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _funil(monkeypatch, _painel_funil([_no_funil()]))

    assert main(["canal", "ver-funil", "--dias", "7"]) == 0
    assert recebidos == [7]


def test_canal_ver_funil_sem_desempenho_baixado_mostra_o_alcance_e_ensina_a_baixar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _funil(monkeypatch, _painel_funil([_no_funil(desempenho=None)], desempenho_baixado=False))

    assert main(["canal", "ver-funil", "--dias", "20"]) == 0

    saida = capsys.readouterr().out
    assert "4.123" in saida
    assert "canal baixar-desempenho --dias 20" in saida


def test_canal_ver_funil_video_sem_impressoes_ou_sem_views_mostra_traco(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    videos = [_no_funil("Só views", alcance=None), _no_funil("Só impressões", desempenho=None)]
    _funil(monkeypatch, _painel_funil(videos))

    main(["canal", "ver-funil"])

    linhas = capsys.readouterr().out.splitlines()
    so_views = next(l for l in linhas if "Só views" in l)
    so_impressoes = next(l for l in linhas if "Só impressões" in l)
    assert "4.123" not in so_views and "1.234" in so_views and " -" in so_views
    assert "4.123" in so_impressoes and "1.234" not in so_impressoes and " -" in so_impressoes


def test_canal_ver_funil_marca_poucos_dados_e_explica(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pouco = _no_funil(alcance=ResumoAlcance("id", 40, 1, 0.025))
    _funil(monkeypatch, _painel_funil([pouco]))

    main(["canal", "ver-funil"])

    saida = capsys.readouterr().out
    assert "2,5%*" in saida
    assert "Menos de 100 impressões" in saida


def test_canal_ver_funil_mostra_o_tipo_de_cada_video(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    videos = [
        _no_funil("Um Short", desempenho=DesempenhoVideo("s", 9, 1, 15.0, 90.0, 0, tipo="SHORTS")),
        _no_funil("Um longo", desempenho=DesempenhoVideo("l", 8, 1, 150.0, 30.0, 0, tipo="VIDEO_ON_DEMAND")),
        _no_funil("Sem tipo"),
    ]
    _funil(monkeypatch, _painel_funil(videos))

    main(["canal", "ver-funil"])

    linhas = capsys.readouterr().out.splitlines()
    assert "Tipo" in next(l for l in linhas if "Impressões" in l)
    assert "Short" in next(l for l in linhas if "Um Short" in l)
    assert "Longo" in next(l for l in linhas if "Um longo" in l)
    linha_sem_tipo = next(l for l in linhas if "Sem tipo" in l)
    assert "Short" not in linha_sem_tipo and "Longo" not in linha_sem_tipo


def test_canal_ver_funil_passa_o_limite_escolhido_e_o_rodape_o_cita(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(composicao, "limite_poucos_dados", lambda: 250)
    pouco = _no_funil(alcance=ResumoAlcance("id", 40, 1, 0.025, limite_poucos_dados=250))
    _funil(monkeypatch, _painel_funil([pouco]))

    main(["canal", "ver-funil"])

    assert LIMITES_RECEBIDOS == [250]
    assert "Menos de 250 impressões" in capsys.readouterr().out


def test_canal_ver_funil_avisa_quando_os_titulos_falham(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _funil(monkeypatch, _painel_funil([_no_funil("abc123")], titulos_disponiveis=False))

    main(["canal", "ver-funil"])

    assert "Não consegui buscar os títulos" in capsys.readouterr().out


def test_canal_ver_funil_avisa_historico_curto(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _funil(monkeypatch, _painel_funil([_no_funil()], inicio=date(2026, 11, 25)))

    main(["canal", "ver-funil", "--dias", "28"])

    assert "Você pediu 28 dias, mas só há 9 guardados" in capsys.readouterr().out


def test_canal_ver_funil_sem_nenhum_video_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _funil(monkeypatch, _painel_funil([]))

    assert main(["canal", "ver-funil"]) == 0
    assert "Nenhum vídeo" in capsys.readouterr().out


def test_canal_ver_funil_sem_alcance_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _funil(monkeypatch, SemAlcanceGuardado("Rode: ... canal baixar-ctr"))

    assert main(["canal", "ver-funil"]) == 1
    assert "canal baixar-ctr" in capsys.readouterr().err


# --- executar (ponto de entrada real) -------------------------------------


def test_executar_prepara_os_certificados_antes_de_rodar_o_comando(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sonda.apresentacao import cli

    ordem: list[str] = []
    monkeypatch.setattr(
        composicao, "confiar_nos_certificados_do_windows", lambda: ordem.append("certificados")
    )
    monkeypatch.setattr(cli, "main", lambda argv=None: ordem.append(f"main {argv}") or 7)

    assert cli.executar(["canal", "ver-funil"]) == 7
    assert ordem == ["certificados", "main ['canal', 'ver-funil']"]


# --- sonda canal baixar-retencao ------------------------------------------


def _baixar_retencao(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoRetencao | Exception
) -> list[tuple[int, str | None]]:
    recebidos: list[tuple[int, str | None]] = []

    def baixar(
        alcance: object, desempenho: object, fonte: object, repositorio: object, dias: int,
        video_id: str | None,
    ) -> ResultadoRetencao:
        recebidos.append((dias, video_id))
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    for nome in ("repositorio_alcance", "repositorio_desempenho", "fonte_de_retencao", "repositorio_retencao"):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.baixar_retencao", baixar)
    return recebidos


def test_canal_baixar_retencao_diz_o_video_os_pontos_e_o_periodo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _baixar_retencao(
        monkeypatch, ResultadoRetencao("abc123", date(2026, 11, 25), date(2026, 12, 3), 100)
    )

    assert main(["canal", "baixar-retencao"]) == 0

    saida = capsys.readouterr().out
    assert "abc123" in saida and "100 pontos" in saida and "25/11/2026 a 03/12/2026" in saida
    assert recebidos == [(28, None)]


def test_canal_baixar_retencao_aceita_video_e_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _baixar_retencao(
        monkeypatch, ResultadoRetencao("xyz", date(2026, 11, 27), date(2026, 12, 3), 100)
    )

    assert main(["canal", "baixar-retencao", "--video", "xyz", "--dias", "7"]) == 0
    assert recebidos == [(7, "xyz")]


def test_canal_baixar_retencao_sem_pontos_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_retencao(monkeypatch, ResultadoRetencao("abc", date(2026, 11, 25), date(2026, 12, 3), 0))

    assert main(["canal", "baixar-retencao"]) == 0
    assert "não devolveu pontos" in capsys.readouterr().out


def test_canal_baixar_retencao_sem_desempenho_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_retencao(monkeypatch, SemDesempenhoGuardado("Rode: ... canal baixar-desempenho"))

    assert main(["canal", "baixar-retencao"]) == 1
    assert "canal baixar-desempenho" in capsys.readouterr().err


# --- sonda canal ver-retencao ---------------------------------------------

CURVA_DE_TESTE = CurvaDeRetencao(
    "abc",
    [PontoDeRetencao(0.01, 1.0, 0.5), PontoDeRetencao(0.5, 0.5, 0.6), PontoDeRetencao(1.0, 0.2, None)],
)


def _painel_retencao(
    curva: CurvaDeRetencao | None = CURVA_DE_TESTE,
    duracao: timedelta | None = timedelta(minutes=13),
    titulos_disponiveis: bool = True,
) -> PainelRetencao:
    return PainelRetencao(
        "abc", "Lovecraft inventou o horror cósmico?", duracao,
        date(2026, 11, 25), date(2026, 12, 3), curva, titulos_disponiveis,
    )


def _retencao(
    monkeypatch: pytest.MonkeyPatch, resultado: PainelRetencao | Exception
) -> list[tuple[int, str | None]]:
    recebidos: list[tuple[int, str | None]] = []

    def ver(
        alcance: object, desempenho: object, retencao: object, fonte: object, dias: int,
        video_id: str | None,
    ) -> PainelRetencao:
        recebidos.append((dias, video_id))
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def montaria_antecipada() -> object:
        raise AssertionError("ver-retencao não pode ler a chave antes de precisar dos títulos")

    for nome in ("repositorio_alcance", "repositorio_desempenho", "repositorio_retencao", "fonte_de_titulos"):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", montaria_antecipada)
    monkeypatch.setattr("sonda.apresentacao.cli.ver_retencao", ver)
    return recebidos


def test_canal_ver_retencao_mostra_a_audiencia_nos_momentos_do_video(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _retencao(monkeypatch, _painel_retencao())

    assert main(["canal", "ver-retencao"]) == 0

    saida = capsys.readouterr().out
    assert "Lovecraft inventou o horror cósmico?" in saida
    assert "13:00" in saida  # duração
    assert "25/11/2026 a 03/12/2026" in saida
    linhas = {rotulo: next(l for l in saida.splitlines() if rotulo in l)
              for rotulo in ("0:15", "0:30", "1:00", "1:30", "Meio (6:30)", "Fim (13:00)")}
    assert "99%" in linhas["0:15"] and "97%" in linhas["0:30"]
    assert "93%" in linhas["1:00"] and "89%" in linhas["1:30"]
    assert "50%" in linhas["Meio (6:30)"] and "20%" in linhas["Fim (13:00)"]
    assert recebidos == [(28, None)]


def test_canal_ver_retencao_passa_video_e_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _retencao(monkeypatch, _painel_retencao())

    assert main(["canal", "ver-retencao", "--video", "abc", "--dias", "9"]) == 0
    assert recebidos == [(9, "abc")]


def test_canal_ver_retencao_nao_mostra_momento_depois_do_fim_do_video(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao(duracao=timedelta(seconds=45)))

    main(["canal", "ver-retencao"])

    saida = capsys.readouterr().out
    assert "0:30" in saida
    assert "1:00" not in saida and "1:30" not in saida


def test_canal_ver_retencao_aponta_o_trecho_de_maior_queda(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao())  # a maior queda é de 1% a 50% do vídeo (50 pontos)

    main(["canal", "ver-retencao"])

    assert "Maior queda: entre 0:08 e 6:30 (50 pontos de audiência)" in capsys.readouterr().out


def test_canal_ver_retencao_mostra_desempenho_relativo_e_explica(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao())

    main(["canal", "ver-retencao"])

    saida = capsys.readouterr().out
    assert "vs. parecidos" in saida
    assert "50 = mediana" in saida


def test_canal_ver_retencao_sem_duracao_usa_porcentagem_do_video_e_avisa(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao(duracao=None, titulos_disponiveis=False))

    main(["canal", "ver-retencao"])

    saida = capsys.readouterr().out
    assert "50% do vídeo" in saida
    assert "Sem a duração do vídeo" in saida
    assert "Não consegui buscar os títulos" in saida


def test_canal_ver_retencao_nao_baixada_ensina_o_comando_com_o_video(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao(curva=None))

    assert main(["canal", "ver-retencao", "--dias", "20"]) == 0

    saida = capsys.readouterr().out
    assert "canal baixar-retencao --video abc --dias 20" in saida


def test_canal_ver_retencao_curva_vazia_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, _painel_retencao(curva=CurvaDeRetencao("abc", [])))

    assert main(["canal", "ver-retencao"]) == 0
    assert "não devolveu pontos" in capsys.readouterr().out


def test_canal_ver_retencao_sem_desempenho_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _retencao(monkeypatch, SemDesempenhoGuardado("Rode: ... canal baixar-desempenho"))

    assert main(["canal", "ver-retencao"]) == 1
    assert "canal baixar-desempenho" in capsys.readouterr().err


# --- sonda canal baixar-fontes --------------------------------------------


def _baixar_fontes(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoTrafego | Exception
) -> list[tuple[int, str | None]]:
    recebidos: list[tuple[int, str | None]] = []

    def baixar(
        alcance: object, desempenho: object, fonte: object, repositorio: object, dias: int,
        video_id: str | None,
    ) -> ResultadoTrafego:
        recebidos.append((dias, video_id))
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    for nome in ("repositorio_alcance", "repositorio_desempenho", "fonte_de_trafego", "repositorio_trafego"):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.baixar_trafego", baixar)
    return recebidos


def test_canal_baixar_fontes_diz_o_video_a_quantidade_e_o_periodo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _baixar_fontes(
        monkeypatch, ResultadoTrafego("abc123", date(2026, 11, 25), date(2026, 12, 3), 6)
    )

    assert main(["canal", "baixar-fontes"]) == 0

    saida = capsys.readouterr().out
    assert "abc123" in saida and "6 fontes" in saida and "25/11/2026 a 03/12/2026" in saida
    assert recebidos == [(28, None)]


def test_canal_baixar_fontes_aceita_video_e_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _baixar_fontes(
        monkeypatch, ResultadoTrafego("xyz", date(2026, 11, 27), date(2026, 12, 3), 1)
    )

    assert main(["canal", "baixar-fontes", "--video", "xyz", "--dias", "7"]) == 0
    assert recebidos == [(7, "xyz")]


def test_canal_baixar_fontes_sem_nenhuma_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_fontes(monkeypatch, ResultadoTrafego("abc", date(2026, 11, 25), date(2026, 12, 3), 0))

    assert main(["canal", "baixar-fontes"]) == 0
    assert "não devolveu fontes" in capsys.readouterr().out


def test_canal_baixar_fontes_sem_desempenho_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _baixar_fontes(monkeypatch, SemDesempenhoGuardado("Rode: ... canal baixar-desempenho"))

    assert main(["canal", "baixar-fontes"]) == 1
    assert "canal baixar-desempenho" in capsys.readouterr().err


# --- sonda canal ver-fontes -----------------------------------------------

TRAFEGO_DE_TESTE = TrafegoDoVideo(
    "abc",
    [
        FonteDeTrafego("YT_SEARCH", 300, 1200),
        FonteDeTrafego("RELATED_VIDEO", 150, 480),
        FonteDeTrafego("ALGO_NOVO", 50, 20),
    ],
)


def _painel_trafego(
    trafego: TrafegoDoVideo | None = TRAFEGO_DE_TESTE, titulos_disponiveis: bool = True
) -> PainelTrafego:
    return PainelTrafego(
        "abc", "Lovecraft inventou o horror cósmico?", date(2026, 11, 25), date(2026, 12, 3),
        trafego, titulos_disponiveis,
    )


def _fontes(
    monkeypatch: pytest.MonkeyPatch, resultado: PainelTrafego | Exception
) -> list[tuple[int, str | None]]:
    recebidos: list[tuple[int, str | None]] = []

    def ver(
        alcance: object, desempenho: object, repositorio: object, fonte: object, dias: int,
        video_id: str | None,
    ) -> PainelTrafego:
        recebidos.append((dias, video_id))
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def montaria_antecipada() -> object:
        raise AssertionError("ver-fontes não pode ler a chave antes de precisar do título")

    for nome in ("repositorio_alcance", "repositorio_desempenho", "repositorio_trafego", "fonte_de_titulos"):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", montaria_antecipada)
    monkeypatch.setattr("sonda.apresentacao.cli.ver_trafego", ver)
    return recebidos


def test_canal_ver_fontes_mostra_fontes_em_portugues_com_views_percentual_e_minutos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _fontes(monkeypatch, _painel_trafego())

    assert main(["canal", "ver-fontes"]) == 0

    saida = capsys.readouterr().out
    assert "Lovecraft inventou o horror cósmico?" in saida
    assert "25/11/2026 a 03/12/2026" in saida
    linha_busca = next(l for l in saida.splitlines() if "Busca do YouTube" in l)
    assert "300" in linha_busca and "60,0%" in linha_busca and "1.200" in linha_busca
    linha_relacionados = next(l for l in saida.splitlines() if "Vídeos relacionados" in l)
    assert "30,0%" in linha_relacionados and "480" in linha_relacionados
    assert "ALGO_NOVO" in saida  # fonte desconhecida aparece com o código
    assert recebidos == [(28, None)]


def test_canal_ver_fontes_passa_video_e_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _fontes(monkeypatch, _painel_trafego())

    assert main(["canal", "ver-fontes", "--video", "abc", "--dias", "9"]) == 0
    assert recebidos == [(9, "abc")]


def test_canal_ver_fontes_nao_baixadas_ensina_o_comando_com_o_video(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fontes(monkeypatch, _painel_trafego(trafego=None))

    assert main(["canal", "ver-fontes", "--dias", "20"]) == 0

    assert "canal baixar-fontes --video abc --dias 20" in capsys.readouterr().out


def test_canal_ver_fontes_vazias_diz_isso(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fontes(monkeypatch, _painel_trafego(trafego=TrafegoDoVideo("abc", [])))

    assert main(["canal", "ver-fontes"]) == 0
    assert "não devolveu fontes" in capsys.readouterr().out


def test_canal_ver_fontes_avisa_quando_o_titulo_falha(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fontes(monkeypatch, _painel_trafego(titulos_disponiveis=False))

    main(["canal", "ver-fontes"])

    assert "Não consegui buscar os títulos" in capsys.readouterr().out


def test_canal_ver_fontes_sem_desempenho_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fontes(monkeypatch, SemDesempenhoGuardado("Rode: ... canal baixar-desempenho"))

    assert main(["canal", "ver-fontes"]) == 1
    assert "canal baixar-desempenho" in capsys.readouterr().err


# --- sonda canal relatorio ------------------------------------------------


def _relatorio_canal_cli(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoRelatorioCanal | Exception
) -> list[int]:
    recebidos: list[int] = []
    LIMITES_RECEBIDOS.clear()

    def gerar(
        alcance: object, desempenho: object, retencao: object, trafego: object, fonte: object,
        gravador: object, dias: int, agora: object, limite_poucos_dados: int,
    ) -> ResultadoRelatorioCanal:
        recebidos.append(dias)
        LIMITES_RECEBIDOS.append(limite_poucos_dados)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def montaria_antecipada() -> object:
        raise AssertionError("o relatório não pode ler a chave antes de precisar dos títulos")

    for nome in (
        "repositorio_alcance", "repositorio_desempenho", "repositorio_retencao",
        "repositorio_trafego", "fonte_de_titulos", "gravador_do_relatorio_do_canal",
    ):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", montaria_antecipada)
    monkeypatch.setattr("sonda.apresentacao.cli.gerar_relatorio_canal", gerar)
    return recebidos


def test_canal_relatorio_passa_o_limite_escolhido(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(composicao, "limite_poucos_dados", lambda: 250)
    _relatorio_canal_cli(monkeypatch, ResultadoRelatorioCanal([Path("a.md")], 1, 0))

    main(["canal", "relatorio"])

    assert LIMITES_RECEBIDOS == [250]


def test_canal_relatorio_mostra_os_arquivos_e_a_quantidade_de_videos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _relatorio_canal_cli(
        monkeypatch, ResultadoRelatorioCanal([Path("a_canal.md"), Path("a_canal.csv")], 5, 0)
    )

    assert main(["canal", "relatorio"]) == 0

    saida = capsys.readouterr().out
    assert "Relatório do canal gerado (5 vídeos)" in saida
    assert "a_canal.md" in saida and "a_canal.csv" in saida
    assert "Faltam" not in saida
    assert recebidos == [28]


def test_canal_relatorio_aceita_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _relatorio_canal_cli(monkeypatch, ResultadoRelatorioCanal([Path("x.md")], 1, 0))

    assert main(["canal", "relatorio", "--dias", "7"]) == 0
    assert recebidos == [7]


def test_canal_relatorio_avisa_quando_faltam_dados_e_onde_estao_os_comandos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _relatorio_canal_cli(monkeypatch, ResultadoRelatorioCanal([Path("x.md")], 5, 9))

    main(["canal", "relatorio"])

    saida = capsys.readouterr().out
    assert "Faltam 9 dados" in saida
    assert "O que falta baixar" in saida


def test_canal_relatorio_com_um_video_e_um_dado_usa_o_singular(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _relatorio_canal_cli(monkeypatch, ResultadoRelatorioCanal([Path("x.md")], 1, 1))

    main(["canal", "relatorio"])

    saida = capsys.readouterr().out
    assert "(1 vídeo)" in saida and "Falta 1 dado" in saida


def test_canal_relatorio_sem_alcance_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _relatorio_canal_cli(monkeypatch, SemAlcanceGuardado("Rode: ... canal baixar-ctr"))

    assert main(["canal", "relatorio"]) == 1
    assert "canal baixar-ctr" in capsys.readouterr().err


# --- sonda canal atualizar ------------------------------------------------


def _resultado_da_atualizacao(
    dias_novos: int = 2, ja: int = 31, videos: int = 5, retencoes: int = 5, fontes: int = 5,
    fora: int = 0, falhas: list[Falha] | None = None,
) -> ResultadoAtualizacao:
    return ResultadoAtualizacao(
        alcance=ResultadoDownload(dias_novos, ja, dias_novos * 4),
        desempenho=ResultadoDesempenho(date(2026, 11, 6), date(2026, 12, 5), 5),
        videos=videos, videos_fora_do_limite=fora, retencoes=retencoes, fontes=fontes,
        falhas=falhas or [],
    )


def _atualizar_cli(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoAtualizacao | Exception
) -> list[int]:
    recebidos: list[int] = []

    def atualizar(
        relatorios: object, analytics: object, alcance: object, desempenho: object,
        retencao: object, trafego: object, dias: int, progresso: object,
    ) -> ResultadoAtualizacao:
        recebidos.append(dias)
        progresso("Baixando impressões e CTR (só os dias novos)...")  # type: ignore[operator]
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    for nome in (
        "relatorios_em_lote", "fonte_de_analytics", "repositorio_alcance",
        "repositorio_desempenho", "repositorio_retencao", "repositorio_trafego",
    ):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.atualizar_canal", atualizar)
    return recebidos


def test_canal_atualizar_mostra_o_andamento_e_o_resumo_de_cada_etapa(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _atualizar_cli(monkeypatch, _resultado_da_atualizacao())

    assert main(["canal", "atualizar"]) == 0

    saida = capsys.readouterr().out
    assert "Baixando impressões e CTR" in saida  # o andamento aparece durante a atualização
    assert "2 dias novos" in saida and "31 já estavam guardados" in saida
    assert "5 vídeos de 06/11/2026 a 05/12/2026" in saida
    assert "Retenção: 5 de 5 vídeos" in saida
    assert "Fontes de tráfego: 5 de 5 vídeos" in saida
    assert "canal relatorio" in saida  # o próximo passo
    assert recebidos == [28]


def test_canal_atualizar_aceita_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _atualizar_cli(monkeypatch, _resultado_da_atualizacao())

    assert main(["canal", "atualizar", "--dias", "7"]) == 0
    assert recebidos == [7]


def test_canal_atualizar_sem_dia_novo_diz_que_o_alcance_ja_estava_em_dia(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao(dias_novos=0, ja=33))

    main(["canal", "atualizar"])

    assert "nenhum dia novo" in capsys.readouterr().out


def test_canal_atualizar_avisa_quando_ficaram_videos_de_fora(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao(videos=10, retencoes=10, fontes=10, fora=3))

    main(["canal", "atualizar"])

    saida = capsys.readouterr().out
    assert "10 mais vistos" in saida and "3 ficaram de fora" in saida


def test_canal_atualizar_agrupa_as_falhas_pela_mensagem(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    falhas = [
        Falha("retenção", "a", "Erro 403 na Analytics API: forbidden"),
        Falha("fontes de tráfego", "a", "Erro 403 na Analytics API: forbidden"),
        Falha("retenção", "b", "Erro 403 na Analytics API: forbidden"),
    ]
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao(retencoes=3, fontes=4, falhas=falhas))

    assert main(["canal", "atualizar"]) == 0

    saida = capsys.readouterr().out
    assert "3 itens não foram baixados" in saida
    assert saida.count("Erro 403 na Analytics API: forbidden") == 1  # a mesma mensagem, uma vez


def test_canal_atualizar_sem_videos_nao_mostra_retencao_nem_fontes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao(videos=0, retencoes=0, fontes=0))

    main(["canal", "atualizar"])

    saida = capsys.readouterr().out
    assert "Retenção:" not in saida and "Fontes de tráfego:" not in saida
    assert "Nenhum vídeo teve views" in saida


def test_canal_atualizar_sem_job_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _atualizar_cli(monkeypatch, SemJobDeAlcance("Ainda não há job. Rode: ... canal ativar-ctr"))

    assert main(["canal", "atualizar"]) == 1
    assert "canal ativar-ctr" in capsys.readouterr().err


def test_canal_atualizar_com_falhas_aponta_o_tentar_de_novo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    falhas = [Falha("retenção", "a", "Erro 500")]
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao(retencoes=4, falhas=falhas))

    main(["canal", "atualizar"])

    assert "canal tentar-de-novo" in capsys.readouterr().out


def test_canal_atualizar_sem_falhas_nao_fala_em_tentar_de_novo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _atualizar_cli(monkeypatch, _resultado_da_atualizacao())

    main(["canal", "atualizar"])

    assert "tentar-de-novo" not in capsys.readouterr().out


# --- sonda canal tentar-de-novo -------------------------------------------


def _resultado_do_completar(
    videos: int = 2, completos: int = 3, retencoes: int = 2, fontes: int = 1, fora: int = 0,
    falhas: list[Falha] | None = None,
) -> ResultadoCompletar:
    return ResultadoCompletar(videos, completos, fora, retencoes, fontes, falhas or [])


def _completar_cli(
    monkeypatch: pytest.MonkeyPatch, resultado: ResultadoCompletar | Exception
) -> list[int]:
    recebidos: list[int] = []

    def completar(
        analytics: object, alcance: object, desempenho: object, retencao: object,
        trafego: object, dias: int, progresso: object,
    ) -> ResultadoCompletar:
        recebidos.append(dias)
        progresso("Baixando retenção e fontes de tráfego de 2 vídeos...")  # type: ignore[operator]
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    for nome in (
        "fonte_de_analytics", "repositorio_alcance", "repositorio_desempenho",
        "repositorio_retencao", "repositorio_trafego",
    ):
        monkeypatch.setattr(composicao, nome, lambda: object())
    monkeypatch.setattr("sonda.apresentacao.cli.completar_canal", completar)
    return recebidos


def test_canal_tentar_de_novo_mostra_andamento_e_resumo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    recebidos = _completar_cli(monkeypatch, _resultado_do_completar())

    assert main(["canal", "tentar-de-novo"]) == 0

    saida = capsys.readouterr().out
    assert "Baixando retenção e fontes" in saida
    assert "Retenção: 2 baixadas" in saida and "Fontes de tráfego: 1 baixada" in saida
    assert "3 já estavam completos" in saida
    assert "canal relatorio" in saida
    assert recebidos == [28]


def test_canal_tentar_de_novo_aceita_dias(monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _completar_cli(monkeypatch, _resultado_do_completar())

    assert main(["canal", "tentar-de-novo", "--dias", "7"]) == 0
    assert recebidos == [7]


def test_canal_tentar_de_novo_com_tudo_completo_diz_que_nao_ha_o_que_baixar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _completar_cli(monkeypatch, _resultado_do_completar(videos=0, completos=5, retencoes=0, fontes=0))

    assert main(["canal", "tentar-de-novo"]) == 0

    saida = capsys.readouterr().out
    assert "Nada a baixar" in saida and "5" in saida
    assert "Retenção:" not in saida


def test_canal_tentar_de_novo_agrupa_as_falhas_e_sai_com_um(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    falhas = [Falha("retenção", "a", "Erro 500"), Falha("fontes de tráfego", "a", "Erro 500")]
    _completar_cli(monkeypatch, _resultado_do_completar(retencoes=1, fontes=0, falhas=falhas))

    assert main(["canal", "tentar-de-novo"]) == 1

    saida = capsys.readouterr().out
    assert "2 itens continuam sem baixar" in saida
    assert saida.count("Erro 500") == 1
    assert "tentar-de-novo" in saida  # dá para repetir


def test_canal_tentar_de_novo_sem_desempenho_explica_sem_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _completar_cli(monkeypatch, SemDesempenhoGuardado("Ainda não há desempenho. Rode: ... canal atualizar"))

    assert main(["canal", "tentar-de-novo"]) == 1
    assert "canal atualizar" in capsys.readouterr().err


# --- sonda app (Fase 2) ---------------------------------------------------


def test_app_abre_a_janela_e_devolve_o_codigo_de_saida(monkeypatch: pytest.MonkeyPatch) -> None:
    aberturas: list[bool] = []
    monkeypatch.setattr("sonda.apresentacao.app.abrir", lambda: aberturas.append(True) or 0)

    assert main(["app"]) == 0
    assert aberturas == [True]


def test_app_esta_na_lista_de_subcomandos() -> None:
    assert "app" in SUBCOMANDOS


# --- sonda configurar backup -------------------------------------------------------------


class _CopiadorDoBancoFalso:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro = erro

    def fazer(self, nome_base: str):
        from sonda.dominio.backup import InfoDoBackup

        if self.erro:
            raise self.erro
        return InfoDoBackup(Path(f"C:/dados/backups/{nome_base}.db"), AGORA_FIXA, 389_120)

    def ultimo(self):
        return None


def test_configurar_backup_faz_a_copia_e_mostra_onde_e_o_tamanho(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ambiente_falso.setattr(composicao, "copiador_do_banco", lambda: _CopiadorDoBancoFalso())
    ambiente_falso.setattr(composicao, "agora", lambda: AGORA_FIXA)

    assert main(["configurar", "backup"]) == 0

    saida = capsys.readouterr().out
    assert "Backup salvo em:" in saida and "sonda_" in saida and ".db" in saida
    assert "380 KB" in saida


def test_configurar_backup_com_erro_de_disco_explica_sem_traceback(
    ambiente_falso: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ambiente_falso.setattr(
        composicao, "copiador_do_banco", lambda: _CopiadorDoBancoFalso(OSError(28, "Não há espaço no disco"))
    )
    ambiente_falso.setattr(composicao, "agora", lambda: AGORA_FIXA)

    assert main(["configurar", "backup"]) == 1

    assert "Não consegui fazer o backup: Não há espaço no disco" in capsys.readouterr().err
