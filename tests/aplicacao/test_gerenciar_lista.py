import pytest

from sonda.aplicacao.gerenciar_lista import (
    CanalForaDaLista,
    CanalJaNaLista,
    adicionar_canal,
    listar_canais,
    remover_canal,
)
from sonda.dominio.modelos import Canal


class RepositorioFalso:
    def __init__(self, canais: list[Canal] | None = None) -> None:
        self.canais = list(canais or [])

    def carregar(self) -> list[Canal]:
        return list(self.canais)

    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


class FonteCanaisFalsa:
    def __init__(self) -> None:
        self.consultados: list[str] = []

    def canal(self, canal_id: str) -> Canal:
        self.consultados.append(canal_id)
        return Canal(canal_id, f"Nome de {canal_id}")


def test_adicionar_busca_o_nome_e_guarda_no_fim_da_lista() -> None:
    repositorio = RepositorioFalso([Canal("UCa", "A")])
    canal = adicionar_canal(repositorio, FonteCanaisFalsa(), "UCb")
    assert canal == Canal("UCb", "Nome de UCb")
    assert repositorio.canais == [Canal("UCa", "A"), Canal("UCb", "Nome de UCb")]


def test_adicionar_canal_repetido_nao_gasta_cota() -> None:
    fonte = FonteCanaisFalsa()
    with pytest.raises(CanalJaNaLista, match="UCa"):
        adicionar_canal(RepositorioFalso([Canal("UCa", "A")]), fonte, "UCa")
    assert fonte.consultados == []


def test_remover_tira_o_canal_e_devolve_quem_saiu() -> None:
    repositorio = RepositorioFalso([Canal("UCa", "A"), Canal("UCb", "B")])
    assert remover_canal(repositorio, "UCa") == Canal("UCa", "A")
    assert repositorio.canais == [Canal("UCb", "B")]


def test_remover_canal_fora_da_lista_explica() -> None:
    with pytest.raises(CanalForaDaLista, match="UCx"):
        remover_canal(RepositorioFalso([Canal("UCa", "A")]), "UCx")


def test_listar_devolve_os_canais_na_ordem() -> None:
    canais = [Canal("UCa", "A"), Canal("UCb", "B")]
    assert listar_canais(RepositorioFalso(canais)) == canais
