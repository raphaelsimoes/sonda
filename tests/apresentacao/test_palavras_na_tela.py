from sonda.apresentacao.palavras_na_tela import (
    adicionar_da_tela,
    cadastrar_sugestoes_da_tela,
    linhas_de_palavras,
    linhas_de_sugestoes,
    remover_da_tela,
    resumo_das_palavras,
    sugestoes_dos_outliers,
)
from datetime import UTC, datetime

from sonda.dominio.modelos import Outlier, Video
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.sugestoes import Sugestao
from sonda.dominio.tipo_video import TipoVideo


class _Repositorio:
    def __init__(self, palavras: list[Palavra] | None = None) -> None:
        self.itens = list(palavras or [])

    def carregar(self) -> list[Palavra]:
        return list(self.itens)

    def salvar(self, palavras: list[Palavra]) -> None:
        self.itens = list(palavras)


def test_linhas_mostram_idioma_e_termo_com_chave_unica() -> None:
    repositorio = _Repositorio([Palavra("lovecraft", Idioma.PT), Palavra("lovecraft", Idioma.EN)])

    linhas = linhas_de_palavras(repositorio)

    assert [(l.idioma, l.termo) for l in linhas] == [("pt", "lovecraft"), ("en", "lovecraft")]
    assert len({l.chave for l in linhas}) == 2


def test_resumo_conta_por_idioma_e_explica_quando_esta_vazio() -> None:
    cheio = _Repositorio([Palavra("a", Idioma.PT), Palavra("b", Idioma.PT), Palavra("c", Idioma.EN)])

    assert resumo_das_palavras(cheio) == "3 palavras cadastradas (2 em português, 1 em inglês)."
    assert resumo_das_palavras(_Repositorio([Palavra("a", Idioma.EN)])) == (
        "1 palavra cadastrada (0 em português, 1 em inglês)."
    )
    assert resumo_das_palavras(_Repositorio()) == (
        "Nenhuma palavra cadastrada. Sem palavras, a descoberta não tem o que buscar."
    )


def test_adicionar_grava_e_confirma() -> None:
    repositorio = _Repositorio()

    resultado = adicionar_da_tela("  mitos   de cthulhu ", Idioma.PT, repositorio)

    assert not resultado.erro
    assert resultado.mensagem == "Adicionada: [pt] mitos de cthulhu"
    assert repositorio.itens == [Palavra("mitos de cthulhu", Idioma.PT)]


def test_adicionar_vazia_ou_repetida_explica_e_nao_grava() -> None:
    repositorio = _Repositorio([Palavra("Lovecraft", Idioma.PT)])

    vazia = adicionar_da_tela("   ", Idioma.PT, repositorio)
    repetida = adicionar_da_tela("lovecraft", Idioma.PT, repositorio)

    assert vazia.erro and vazia.mensagem == "O termo não pode ficar vazio."
    assert repetida.erro and "já está cadastrada" in repetida.mensagem
    assert len(repositorio.itens) == 1


def test_remover_varias_pelas_chaves_e_avisa_das_que_nao_estavam() -> None:
    repositorio = _Repositorio([Palavra("a", Idioma.PT), Palavra("b", Idioma.EN), Palavra("c", Idioma.PT)])
    a, b, _ = linhas_de_palavras(repositorio)

    linhas = remover_da_tela([a.chave, b.chave, "pt|inexistente"], repositorio)

    assert linhas == ["Removida: [pt] a", "Removida: [en] b", "A palavra 'inexistente' não está cadastrada em pt."]
    assert repositorio.itens == [Palavra("c", Idioma.PT)]


def test_linhas_de_sugestoes_numeram_e_marcam_idioma_incerto() -> None:
    sugestoes = [Sugestao("ranking", 3, Idioma.PT), Sugestao("explicado", 1, None)]

    linhas = linhas_de_sugestoes(sugestoes)

    assert [(l.numero, l.termo, l.idioma, l.titulos) for l in linhas] == [
        (1, "ranking", "pt", "3 títulos"), (2, "explicado", "pt?", "1 título"),
    ]


def test_cadastrar_sugestoes_pelos_numeros_e_relata() -> None:
    repositorio = _Repositorio([Palavra("repetida", Idioma.PT)])
    sugestoes = [Sugestao("ranking", 3, Idioma.PT), Sugestao("repetida", 2, Idioma.PT)]

    linhas = cadastrar_sugestoes_da_tela(sugestoes, [1, 2, 9], repositorio)

    assert linhas == ["Cadastrada: [pt] ranking", "Já estavam cadastradas: repetida", "Ignorados (não são números da lista): 9"]
    assert Palavra("ranking", Idioma.PT) in repositorio.itens


def _outlier(titulo: str, tipo: TipoVideo = TipoVideo.LONGO) -> Outlier:
    video = Video(titulo, "UC1", 100, datetime(2026, 1, 1, tzinfo=UTC), tipo, titulo, "Canal")
    return Outlier(video, 5.0)


def test_sugestoes_vem_dos_titulos_dos_outliers_longos_sem_repetir_as_cadastradas() -> None:
    outliers = [
        _outlier("Ranking dos contos de Lovecraft"), _outlier("Ranking dos mitos de Cthulhu"),
        _outlier("Ranking short", TipoVideo.SHORT),
    ]
    repositorio = _Repositorio([Palavra("lovecraft", Idioma.PT)])

    sugestoes = sugestoes_dos_outliers(outliers, repositorio)

    termos = [s.termo for s in sugestoes]
    assert "ranking" in termos and "lovecraft" not in termos
