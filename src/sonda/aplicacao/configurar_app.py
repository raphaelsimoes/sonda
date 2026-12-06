"""Casos de uso da primeira configuração: guardar a chave da Data API e o client OAuth.

O usuário nunca abre arquivo: cola a chave e escolhe o JSON do client, e o app grava no lugar
certo. Nenhuma mensagem de erro repete o conteúdo de um segredo.
"""

import json

from sonda.aplicacao.portas import GuardaDeSegredos, ConferidorDeChave
from sonda.dominio.erros import ErroSonda


class ChaveInvalida(ErroSonda):
    """A chave colada não serve (vazia, mal copiada ou recusada pela Data API)."""


class ClienteInvalido(ErroSonda):
    """O arquivo escolhido não é um client OAuth do tipo Aplicativo para computador."""


class ClienteJaExiste(ErroSonda):
    """Já há um client guardado; trocar exige confirmação."""


def salvar_chave(chave_colada: str, conferidor: ConferidorDeChave, segredos: GuardaDeSegredos) -> None:
    """Confere a chave com uma consulta de 1 unidade e só então a grava."""
    chave = chave_colada.strip().strip("\"'").strip()
    if not chave:
        raise ChaveInvalida("Cole a chave da Data API no campo antes de salvar.")
    if any(caractere.isspace() for caractere in chave):
        raise ChaveInvalida(
            "A chave tem espaço ou quebra de linha no meio. Copie de novo, inteira e sem espaços."
        )
    conferidor.conferir(chave)
    segredos.salvar_chave(chave)


def importar_cliente(conteudo: str, segredos: GuardaDeSegredos, substituir: bool = False) -> None:
    """Confere o JSON do client e o guarda; um client antigo só sai do caminho com `substituir`."""
    _conferir_cliente(conteudo)
    if segredos.quantos_clientes() > 0:
        if not substituir:
            raise ClienteJaExiste(
                "Já existe um client OAuth guardado. Se você criou outro e quer trocar, confirme; "
                "o antigo fica arquivado, não é apagado. Depois será preciso entrar de novo."
            )
        segredos.arquivar_clientes()
    segredos.guardar_cliente(conteudo)


def _conferir_cliente(conteudo: str) -> None:
    try:
        dados = json.loads(conteudo)
    except ValueError:
        dados = None
    if isinstance(dados, dict) and "web" in dados and "installed" not in dados:
        raise ClienteInvalido(
            "Esse client é do tipo Aplicativo da Web. Crie, nas Credenciais do Google Cloud, "
            "um ID do cliente OAuth do tipo Aplicativo para computador e baixe o JSON dele."
        )
    instalado = dados.get("installed") if isinstance(dados, dict) else None
    if not isinstance(instalado, dict) or not instalado.get("client_id") or not instalado.get("client_secret"):
        raise ClienteInvalido(
            "Esse arquivo não parece o JSON de um client OAuth do Google. Baixe o JSON do client "
            "(tipo Aplicativo para computador) em Credenciais, no Google Cloud, e escolha-o aqui."
        )
