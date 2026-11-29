from pathlib import Path

from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.modelos import Canal
from sonda.infraestrutura.candidatos_sqlite import RepositorioCandidatosSqlite
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite


def _candidato(canal_id: str, decisao: Decisao = Decisao.PENDENTE) -> Candidato:
    return Candidato(
        canal=Canal(canal_id, "Gabinete do Indizível"),
        video_id=f"video-{canal_id}",
        video_titulo="O Necronomicon existe? Ação e mistério",
        razao=7.25,
        termos=("lovecraft", "horror cósmico"),
        decisao=decisao,
    )


def test_banco_novo_nao_tem_candidatos(tmp_path: Path) -> None:
    assert RepositorioCandidatosSqlite(tmp_path / "sonda.db").carregar() == []


def test_salva_e_carrega_todos_os_campos_na_ordem(tmp_path: Path) -> None:
    candidatos = [_candidato("UCb", Decisao.ADIADO), _candidato("UCa")]
    RepositorioCandidatosSqlite(tmp_path / "sonda.db").salvar(candidatos)
    assert RepositorioCandidatosSqlite(tmp_path / "sonda.db").carregar() == candidatos


def test_salvar_substitui_o_conteudo_anterior(tmp_path: Path) -> None:
    repositorio = RepositorioCandidatosSqlite(tmp_path / "sonda.db")
    repositorio.salvar([_candidato("UCa"), _candidato("UCb")])
    repositorio.salvar([_candidato("UCb", Decisao.REJEITADO)])
    assert repositorio.carregar() == [_candidato("UCb", Decisao.REJEITADO)]


def test_candidato_sem_termos_volta_com_tupla_vazia(tmp_path: Path) -> None:
    sem_termos = Candidato(Canal("UCa", "A"), "v", "T", 3.0, termos=())
    repositorio = RepositorioCandidatosSqlite(tmp_path / "sonda.db")
    repositorio.salvar([sem_termos])
    assert repositorio.carregar() == [sem_termos]


def test_divide_o_arquivo_com_a_lista_sem_um_apagar_o_outro(tmp_path: Path) -> None:
    caminho = tmp_path / "sonda.db"
    RepositorioListaSqlite(caminho).salvar([Canal("UCl", "Na lista")])
    RepositorioCandidatosSqlite(caminho).salvar([_candidato("UCa")])
    assert RepositorioListaSqlite(caminho).carregar() == [Canal("UCl", "Na lista")]
    assert RepositorioCandidatosSqlite(caminho).carregar() == [_candidato("UCa")]
