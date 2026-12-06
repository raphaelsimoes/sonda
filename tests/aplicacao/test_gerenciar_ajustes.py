import pytest

from sonda.aplicacao.gerenciar_ajustes import (
    CHAVE_COR_DE_DESTAQUE,
    CHAVE_TEMA,
    cor_de_destaque,
    definir_cor_de_destaque,
    definir_tema,
    restaurar_aparencia,
    tema_escolhido,
    definir_limite_poucos_dados,
    limite_poucos_dados,
    restaurar_limite_poucos_dados,
)
from sonda.dominio.erros import ErroSonda
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS


class _Ajustes:
    def __init__(self) -> None:
        self.valores: dict[str, str] = {}

    def ler(self, chave: str) -> str | None:
        return self.valores.get(chave)

    def gravar(self, chave: str, valor: str) -> None:
        self.valores[chave] = valor

    def apagar(self, chave: str) -> None:
        self.valores.pop(chave, None)


def test_sem_ajuste_vale_o_padrao_de_fabrica() -> None:
    assert limite_poucos_dados(_Ajustes()) == LIMITE_POUCOS_DADOS == 100


def test_definir_muda_o_limite() -> None:
    ajustes = _Ajustes()

    definir_limite_poucos_dados(ajustes, 250)

    assert limite_poucos_dados(ajustes) == 250


@pytest.mark.parametrize("invalido", [0, -5])
def test_limite_menor_que_um_e_recusado_em_portugues(invalido: int) -> None:
    ajustes = _Ajustes()

    with pytest.raises(ErroSonda, match="pelo menos 1"):
        definir_limite_poucos_dados(ajustes, invalido)

    assert limite_poucos_dados(ajustes) == LIMITE_POUCOS_DADOS  # nada foi gravado


def test_restaurar_volta_ao_padrao() -> None:
    ajustes = _Ajustes()
    definir_limite_poucos_dados(ajustes, 250)

    restaurar_limite_poucos_dados(ajustes)

    assert limite_poucos_dados(ajustes) == LIMITE_POUCOS_DADOS


def test_valor_estragado_no_banco_cai_no_padrao_em_vez_de_quebrar() -> None:
    ajustes = _Ajustes()
    ajustes.gravar("limite_poucos_dados", "abc")

    assert limite_poucos_dados(ajustes) == LIMITE_POUCOS_DADOS


TEMAS_VALIDOS = ("neutro-escuro", "neutro-claro", "gabinete")


def test_sem_escolha_o_tema_e_o_padrao_e_nao_ha_cor_de_destaque() -> None:
    ajustes = _Ajustes()

    assert tema_escolhido(ajustes, TEMAS_VALIDOS, "neutro-escuro") == "neutro-escuro"
    assert cor_de_destaque(ajustes) is None


def test_tema_escolhido_fica_guardado_e_valor_estragado_vira_o_padrao() -> None:
    ajustes = _Ajustes()

    definir_tema(ajustes, "gabinete", TEMAS_VALIDOS)
    assert ajustes.valores[CHAVE_TEMA] == "gabinete"
    assert tema_escolhido(ajustes, TEMAS_VALIDOS, "neutro-escuro") == "gabinete"
    ajustes.valores[CHAVE_TEMA] = "lixo"
    assert tema_escolhido(ajustes, TEMAS_VALIDOS, "neutro-escuro") == "neutro-escuro"


def test_tema_desconhecido_e_recusado_sem_gravar() -> None:
    ajustes = _Ajustes()

    with pytest.raises(ErroSonda, match="tema"):
        definir_tema(ajustes, "inexistente", TEMAS_VALIDOS)

    assert ajustes.valores == {}


def test_cor_de_destaque_guarda_em_maiuscula_e_cor_estragada_vira_nada() -> None:
    ajustes = _Ajustes()

    definir_cor_de_destaque(ajustes, "#f5d90a")
    assert ajustes.valores[CHAVE_COR_DE_DESTAQUE] == "#F5D90A" and cor_de_destaque(ajustes) == "#F5D90A"
    ajustes.valores[CHAVE_COR_DE_DESTAQUE] = "azul"
    assert cor_de_destaque(ajustes) is None


def test_cor_invalida_e_recusada_sem_gravar() -> None:
    ajustes = _Ajustes()

    with pytest.raises(ErroSonda, match="cor"):
        definir_cor_de_destaque(ajustes, "azul")

    assert ajustes.valores == {}


def test_restaurar_aparencia_apaga_tema_e_cor_mas_nao_mexe_em_poucos_dados() -> None:
    ajustes = _Ajustes()
    definir_tema(ajustes, "gabinete", TEMAS_VALIDOS)
    definir_cor_de_destaque(ajustes, "#F5D90A")
    definir_limite_poucos_dados(ajustes, 250)

    restaurar_aparencia(ajustes)

    assert ajustes.valores == {"limite_poucos_dados": "250"}
