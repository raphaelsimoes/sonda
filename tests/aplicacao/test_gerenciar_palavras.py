import pytest

from sonda.aplicacao.gerenciar_palavras import (
    PalavraForaDaLista,
    PalavraJaExiste,
    TermoInvalido,
    adicionar_palavra,
    listar_palavras,
    remover_palavra,
)
from sonda.dominio.palavras import Idioma, Palavra


class RepositorioFalso:
    def __init__(self, palavras: list[Palavra] | None = None) -> None:
        self.palavras = list(palavras or [])

    def carregar(self) -> list[Palavra]:
        return list(self.palavras)

    def salvar(self, palavras: list[Palavra]) -> None:
        self.palavras = list(palavras)


def test_adicionar_guarda_no_fim_da_lista() -> None:
    repositorio = RepositorioFalso([Palavra("lovecraft", Idioma.PT)])
    palavra = adicionar_palavra(repositorio, "horror cósmico", Idioma.PT)
    assert palavra == Palavra("horror cósmico", Idioma.PT)
    assert repositorio.palavras == [
        Palavra("lovecraft", Idioma.PT),
        Palavra("horror cósmico", Idioma.PT),
    ]


def test_adicionar_limpa_os_espacos_do_termo() -> None:
    repositorio = RepositorioFalso()
    adicionar_palavra(repositorio, "  horror   cósmico \t", Idioma.PT)
    assert repositorio.palavras == [Palavra("horror cósmico", Idioma.PT)]


@pytest.mark.parametrize("termo", ["", "   ", "\t\n"])
def test_termo_vazio_e_recusado(termo: str) -> None:
    repositorio = RepositorioFalso()
    with pytest.raises(TermoInvalido, match="vazio"):
        adicionar_palavra(repositorio, termo, Idioma.PT)
    assert repositorio.palavras == []


def test_termo_repetido_no_mesmo_idioma_ignora_maiusculas_e_espacos() -> None:
    repositorio = RepositorioFalso([Palavra("Horror Cósmico", Idioma.PT)])
    with pytest.raises(PalavraJaExiste, match="horror cósmico"):
        adicionar_palavra(repositorio, " horror  cósmico", Idioma.PT)


def test_o_mesmo_termo_pode_existir_nos_dois_idiomas() -> None:
    repositorio = RepositorioFalso([Palavra("cthulhu", Idioma.PT)])
    adicionar_palavra(repositorio, "cthulhu", Idioma.EN)
    assert repositorio.palavras == [Palavra("cthulhu", Idioma.PT), Palavra("cthulhu", Idioma.EN)]


def test_remover_tira_a_palavra_e_devolve_quem_saiu() -> None:
    repositorio = RepositorioFalso(
        [Palavra("lovecraft", Idioma.PT), Palavra("lovecraft", Idioma.EN)]
    )
    assert remover_palavra(repositorio, "LOVECRAFT", Idioma.PT) == Palavra("lovecraft", Idioma.PT)
    assert repositorio.palavras == [Palavra("lovecraft", Idioma.EN)]


def test_remover_palavra_inexistente_explica() -> None:
    repositorio = RepositorioFalso([Palavra("lovecraft", Idioma.EN)])
    with pytest.raises(PalavraForaDaLista, match="lovecraft"):
        remover_palavra(repositorio, "lovecraft", Idioma.PT)


def test_listar_devolve_na_ordem_e_pode_filtrar_por_idioma() -> None:
    palavras = [
        Palavra("lovecraft", Idioma.PT),
        Palavra("cosmic horror", Idioma.EN),
        Palavra("cthulhu", Idioma.PT),
    ]
    repositorio = RepositorioFalso(palavras)
    assert listar_palavras(repositorio) == palavras
    assert listar_palavras(repositorio, Idioma.PT) == [palavras[0], palavras[2]]
