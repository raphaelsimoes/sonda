import pytest

from sonda.aplicacao.gerenciar_ajustes import (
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
