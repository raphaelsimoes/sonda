from sonda.apresentacao.ajustes_na_tela import (
    descrever_limite,
    restaurar_padrao,
    salvar_limite,
)
from sonda.aplicacao.gerenciar_ajustes import limite_poucos_dados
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


def test_descreve_o_valor_padrao_e_o_ajustado() -> None:
    padrao = descrever_limite(LIMITE_POUCOS_DADOS)
    ajustado = descrever_limite(250)

    assert padrao == f"Hoje: abaixo de {LIMITE_POUCOS_DADOS} impressões (valor padrão)."
    assert ajustado == f"Hoje: abaixo de 250 impressões (ajustado por você; o padrão é {LIMITE_POUCOS_DADOS})."


def test_salvar_um_numero_valido_grava_e_confirma() -> None:
    ajustes = _Ajustes()

    resultado = salvar_limite("120", ajustes)

    assert not resultado.erro
    assert resultado.mensagem == "Salvo: o CTR de vídeos com menos de 120 impressões leva asterisco."
    assert limite_poucos_dados(ajustes) == 120


def test_aceita_espacos_ao_redor_do_numero() -> None:
    ajustes = _Ajustes()

    assert not salvar_limite("  80 ", ajustes).erro
    assert limite_poucos_dados(ajustes) == 80


def test_texto_que_nao_e_numero_inteiro_explica_e_nao_grava() -> None:
    ajustes = _Ajustes()

    for texto in ("", "abc", "12,5", "1e3"):
        resultado = salvar_limite(texto, ajustes)
        assert resultado.erro
        assert resultado.mensagem == "Digite um número inteiro, de 1 em diante."
    assert ajustes.valores == {}


def test_zero_ou_negativo_e_recusado_sem_gravar() -> None:
    ajustes = _Ajustes()

    for texto in ("0", "-5"):
        resultado = salvar_limite(texto, ajustes)
        assert resultado.erro and "pelo menos 1" in resultado.mensagem
    assert ajustes.valores == {}


def test_voltar_ao_padrao_apaga_o_ajuste() -> None:
    ajustes = _Ajustes()
    salvar_limite("120", ajustes)

    resultado = restaurar_padrao(ajustes)

    assert not resultado.erro
    assert resultado.mensagem == f"Voltou ao valor padrão: {LIMITE_POUCOS_DADOS} impressões."
    assert limite_poucos_dados(ajustes) == LIMITE_POUCOS_DADOS
