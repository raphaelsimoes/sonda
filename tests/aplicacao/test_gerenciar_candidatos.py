from datetime import UTC, datetime

import pytest

from sonda.aplicacao.gerenciar_candidatos import (
    CandidatoDesconhecido,
    candidatos_para_decidir,
    canais_conhecidos,
    decidir,
    registrar_triagem,
)
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.tipo_video import TipoVideo
from sonda.dominio.triagem import ItemTriagem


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


def _item(
    canal_id: str,
    razao: float = 5.0,
    video_id: str = "v1",
    termos: tuple[str, ...] = ("x",),
) -> ItemTriagem:
    video = Video(
        id=video_id,
        canal_id=canal_id,
        views=int(razao * 1000),
        publicado_em=datetime(2026, 10, 1, tzinfo=UTC),
        tipo=TipoVideo.LONGO,
        titulo=f"Título {video_id}",
        canal_nome=f"Canal {canal_id}",
    )
    return ItemTriagem(video=video, inscritos=1000, razao=razao, termos=termos)


def _candidato(
    canal_id: str,
    decisao: Decisao = Decisao.PENDENTE,
    razao: float = 5.0,
    termos: tuple[str, ...] = ("lovecraft",),
    video_id: str = "v1",
) -> Candidato:
    return Candidato(
        canal=Canal(canal_id, f"Canal {canal_id}"),
        video_id=video_id,
        video_titulo=f"Título {video_id}",
        razao=razao,
        termos=termos,
        decisao=decisao,
    )


def _registrar(
    candidatos: RepositorioCandidatosFalso,
    itens: list[ItemTriagem],
    lista: RepositorioListaFalso | None = None,
) -> list[Candidato]:
    return registrar_triagem(candidatos, lista or RepositorioListaFalso(), itens)


def test_canal_novo_vira_candidato_pendente_com_o_video_que_disparou() -> None:
    repositorio = RepositorioCandidatosFalso()
    registrados = _registrar(repositorio, [_item("UCa", 7.5, "vA", ("lovecraft", "cthulhu"))])
    esperado = Candidato(
        canal=Canal("UCa", "Canal UCa"),
        video_id="vA",
        video_titulo="Título vA",
        razao=7.5,
        termos=("lovecraft", "cthulhu"),
        decisao=Decisao.PENDENTE,
    )
    assert registrados == [esperado]
    assert repositorio.candidatos == [esperado]


def test_canal_que_ja_esta_na_lista_nao_vira_candidato() -> None:
    repositorio = RepositorioCandidatosFalso()
    lista = RepositorioListaFalso([Canal("UCa", "A")])
    assert _registrar(repositorio, [_item("UCa")], lista=lista) == []
    assert repositorio.candidatos == []


@pytest.mark.parametrize("decisao", [Decisao.REJEITADO, Decisao.APROVADO])
def test_canal_rejeitado_ou_aprovado_nao_reaparece_nem_muda(decisao: Decisao) -> None:
    antigo = _candidato("UCa", decisao, razao=2.0)
    repositorio = RepositorioCandidatosFalso([antigo])
    assert _registrar(repositorio, [_item("UCa", 9.0)]) == []
    assert repositorio.candidatos == [antigo]


def test_candidato_pendente_que_reaparece_junta_os_termos_sem_duplicar() -> None:
    repositorio = RepositorioCandidatosFalso([_candidato("UCa", termos=("lovecraft", "cthulhu"))])
    _registrar(repositorio, [_item("UCa", termos=("cthulhu", "necronomicon"))])
    assert repositorio.candidatos[0].termos == ("lovecraft", "cthulhu", "necronomicon")


def test_razao_maior_troca_o_video_que_disparou() -> None:
    repositorio = RepositorioCandidatosFalso([_candidato("UCa", razao=3.0, video_id="velho")])
    _registrar(repositorio, [_item("UCa", 8.0, "novo")])
    assert (repositorio.candidatos[0].video_id, repositorio.candidatos[0].razao) == ("novo", 8.0)


def test_razao_menor_mantem_o_video_que_disparou() -> None:
    repositorio = RepositorioCandidatosFalso([_candidato("UCa", razao=8.0, video_id="velho")])
    _registrar(repositorio, [_item("UCa", 3.0, "novo")])
    assert (repositorio.candidatos[0].video_id, repositorio.candidatos[0].razao) == ("velho", 8.0)


def test_candidato_adiado_que_reaparece_continua_adiado() -> None:
    repositorio = RepositorioCandidatosFalso([_candidato("UCa", Decisao.ADIADO)])
    _registrar(repositorio, [_item("UCa", termos=("novo",))])
    assert repositorio.candidatos[0].decisao is Decisao.ADIADO
    assert repositorio.candidatos[0].termos == ("lovecraft", "novo")


def test_para_decidir_traz_pendentes_e_adiados_pela_maior_razao() -> None:
    repositorio = RepositorioCandidatosFalso(
        [
            _candidato("UCa", Decisao.PENDENTE, razao=3.0),
            _candidato("UCb", Decisao.REJEITADO, razao=99.0),
            _candidato("UCc", Decisao.ADIADO, razao=8.0),
            _candidato("UCd", Decisao.APROVADO, razao=50.0),
        ]
    )
    assert [c.canal.id for c in candidatos_para_decidir(repositorio)] == ["UCc", "UCa"]


def test_aprovar_marca_e_poe_o_canal_na_lista_sem_chamar_a_api() -> None:
    candidatos = RepositorioCandidatosFalso([_candidato("UCa")])
    lista = RepositorioListaFalso([Canal("UCz", "Z")])
    resultado = decidir(candidatos, lista, "UCa", Decisao.APROVADO)
    assert resultado.candidato.decisao is Decisao.APROVADO
    assert resultado.entrou_na_lista and not resultado.saiu_da_lista
    assert candidatos.candidatos[0].decisao is Decisao.APROVADO
    assert lista.canais == [Canal("UCz", "Z"), Canal("UCa", "Canal UCa")]


def test_aprovar_canal_que_ja_esta_na_lista_nao_duplica() -> None:
    lista = RepositorioListaFalso([Canal("UCa", "Canal UCa")])
    resultado = decidir(
        RepositorioCandidatosFalso([_candidato("UCa")]), lista, "UCa", Decisao.APROVADO
    )
    assert lista.canais == [Canal("UCa", "Canal UCa")]
    assert not resultado.entrou_na_lista


@pytest.mark.parametrize("decisao", [Decisao.REJEITADO, Decisao.ADIADO])
def test_rejeitar_ou_adiar_canal_fora_da_lista_so_muda_a_decisao(decisao: Decisao) -> None:
    candidatos = RepositorioCandidatosFalso([_candidato("UCa")])
    lista = RepositorioListaFalso([Canal("UCz", "Z")])
    resultado = decidir(candidatos, lista, "UCa", decisao)
    assert candidatos.candidatos[0].decisao is decisao
    assert lista.canais == [Canal("UCz", "Z")]
    assert not resultado.entrou_na_lista and not resultado.saiu_da_lista


@pytest.mark.parametrize("decisao", [Decisao.REJEITADO, Decisao.ADIADO])
def test_rejeitar_ou_adiar_canal_aprovado_tira_da_lista_so_ele(decisao: Decisao) -> None:
    aprovado = _candidato("UCa", Decisao.APROVADO)
    candidatos = RepositorioCandidatosFalso([aprovado])
    lista = RepositorioListaFalso([Canal("UCz", "Z"), Canal("UCa", "Canal UCa")])
    resultado = decidir(candidatos, lista, "UCa", decisao)
    assert resultado.saiu_da_lista and not resultado.entrou_na_lista
    assert resultado.candidato.decisao is decisao
    assert candidatos.candidatos[0].decisao is decisao
    assert lista.canais == [Canal("UCz", "Z")]


def test_adiar_canal_aprovado_faz_ele_voltar_para_a_fila_de_decisao() -> None:
    candidatos = RepositorioCandidatosFalso([_candidato("UCa", Decisao.APROVADO)])
    lista = RepositorioListaFalso([Canal("UCa", "Canal UCa")])
    decidir(candidatos, lista, "UCa", Decisao.ADIADO)
    assert [c.canal.id for c in candidatos_para_decidir(candidatos)] == ["UCa"]


def test_rejeitar_canal_aprovado_tira_ele_da_fila_e_dos_conhecidos_para_sempre() -> None:
    candidatos = RepositorioCandidatosFalso([_candidato("UCa", Decisao.APROVADO)])
    lista = RepositorioListaFalso([Canal("UCa", "Canal UCa")])
    decidir(candidatos, lista, "UCa", Decisao.REJEITADO)
    assert candidatos_para_decidir(candidatos) == []
    assert "UCa" in canais_conhecidos(candidatos, lista)


def test_decidir_canal_desconhecido_explica_qual_e() -> None:
    with pytest.raises(CandidatoDesconhecido, match="UCx"):
        decidir(RepositorioCandidatosFalso(), RepositorioListaFalso(), "UCx", Decisao.REJEITADO)


def test_decisao_pendente_nao_e_uma_decisao() -> None:
    candidatos = RepositorioCandidatosFalso([_candidato("UCa")])
    with pytest.raises(ValueError, match="pendente"):
        decidir(candidatos, RepositorioListaFalso(), "UCa", Decisao.PENDENTE)


def test_canais_conhecidos_sao_os_da_lista_e_os_ja_decididos() -> None:
    candidatos = RepositorioCandidatosFalso(
        [
            _candidato("UCp", Decisao.PENDENTE),
            _candidato("UCd", Decisao.ADIADO),
            _candidato("UCr", Decisao.REJEITADO),
            _candidato("UCv", Decisao.APROVADO),
        ]
    )
    lista = RepositorioListaFalso([Canal("UCl", "Na lista")])
    assert canais_conhecidos(candidatos, lista) == {"UCl", "UCr", "UCv"}
