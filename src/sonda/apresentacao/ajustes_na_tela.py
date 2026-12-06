"""Os textos e a validação da aba "Ajustes": sem NiceGUI, para ser testado sem janela."""

from dataclasses import dataclass

from sonda.aplicacao.gerenciar_ajustes import definir_limite_poucos_dados, restaurar_limite_poucos_dados
from sonda.aplicacao.portas import RepositorioAjustes
from sonda.dominio.erros import ErroSonda
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS

EXPLICACAO_DO_LIMITE = (
    "Poucos dados: o CTR de um vídeo com menos impressões que este número leva um asterisco (*), "
    "porque ainda diz pouco."
)
TEXTO_DE_NUMERO_INVALIDO = "Digite um número inteiro, de 1 em diante."


@dataclass(frozen=True)
class ResultadoDoAjuste:
    mensagem: str
    erro: bool = False


def descrever_limite(limite: int) -> str:
    if limite == LIMITE_POUCOS_DADOS:
        return f"Hoje: abaixo de {limite} impressões (valor padrão)."
    return f"Hoje: abaixo de {limite} impressões (ajustado por você; o padrão é {LIMITE_POUCOS_DADOS})."


def salvar_limite(texto: str, ajustes: RepositorioAjustes) -> ResultadoDoAjuste:
    try:
        limite = int(texto.strip())
    except ValueError:
        return ResultadoDoAjuste(TEXTO_DE_NUMERO_INVALIDO, erro=True)
    try:
        definir_limite_poucos_dados(ajustes, limite)
    except ErroSonda as erro:
        return ResultadoDoAjuste(str(erro), erro=True)
    return ResultadoDoAjuste(f"Salvo: o CTR de vídeos com menos de {limite} impressões leva asterisco.")


def restaurar_padrao(ajustes: RepositorioAjustes) -> ResultadoDoAjuste:
    restaurar_limite_poucos_dados(ajustes)
    return ResultadoDoAjuste(f"Voltou ao valor padrão: {LIMITE_POUCOS_DADOS} impressões.")
