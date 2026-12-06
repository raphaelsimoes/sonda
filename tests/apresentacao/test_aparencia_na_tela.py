from sonda.aplicacao.gerenciar_ajustes import (
    CHAVE_COR_DE_DESTAQUE,
    CHAVE_TEMA,
    definir_limite_poucos_dados,
    limite_poucos_dados,
)
from sonda.apresentacao.aparencia_na_tela import (
    OPCOES_DE_TEMA,
    descrever_aparencia,
    restaurar_a_aparencia,
    trocar_cor,
    trocar_tema,
)


class _Ajustes:
    def __init__(self) -> None:
        self.valores: dict[str, str] = {}

    def ler(self, chave: str) -> str | None:
        return self.valores.get(chave)

    def gravar(self, chave: str, valor: str) -> None:
        self.valores[chave] = valor

    def apagar(self, chave: str) -> None:
        self.valores.pop(chave, None)


def test_as_opcoes_de_tema_tem_id_e_nome_em_portugues() -> None:
    assert OPCOES_DE_TEMA == {
        "neutro-escuro": "Neutro escuro",
        "neutro-claro": "Neutro claro",
        "gabinete": "Gabinete do Indizível",
    }


def test_trocar_tema_guarda_e_confirma() -> None:
    ajustes = _Ajustes()

    resultado = trocar_tema("gabinete", ajustes)

    assert not resultado.erro
    assert ajustes.valores[CHAVE_TEMA] == "gabinete"
    assert "Gabinete do Indizível" in resultado.mensagem


def test_tema_que_nao_existe_vira_erro_e_nao_grava() -> None:
    ajustes = _Ajustes()

    resultado = trocar_tema("inexistente", ajustes)

    assert resultado.erro and CHAVE_TEMA not in ajustes.valores


def test_trocar_cor_aceita_hexadecimal_com_ou_sem_espaco_e_guarda_maiuscula() -> None:
    ajustes = _Ajustes()

    resultado = trocar_cor("  #f5d90a ", ajustes)

    assert not resultado.erro
    assert ajustes.valores[CHAVE_COR_DE_DESTAQUE] == "#F5D90A"


def test_cor_invalida_explica_o_formato_e_nao_grava() -> None:
    ajustes = _Ajustes()

    for texto in ("vermelho", "#fff", "", "F5D90A"):
        resultado = trocar_cor(texto, ajustes)
        assert resultado.erro and "#RRGGBB" in resultado.mensagem

    assert CHAVE_COR_DE_DESTAQUE not in ajustes.valores


def test_restaurar_volta_tema_e_cor_sem_mexer_em_poucos_dados() -> None:
    ajustes = _Ajustes()
    trocar_tema("gabinete", ajustes)
    trocar_cor("#F5D90A", ajustes)
    definir_limite_poucos_dados(ajustes, 250)

    resultado = restaurar_a_aparencia(ajustes)

    assert not resultado.erro
    assert CHAVE_TEMA not in ajustes.valores and CHAVE_COR_DE_DESTAQUE not in ajustes.valores
    assert limite_poucos_dados(ajustes) == 250


def test_descrever_a_aparencia_diz_tema_e_cor() -> None:
    assert descrever_aparencia("neutro-escuro", None) == "Hoje: Neutro escuro, com a cor de destaque do tema."
    assert descrever_aparencia("gabinete", "#F5D90A") == (
        "Hoje: Gabinete do Indizível, com a cor de destaque #F5D90A (escolhida por você)."
    )
