"""Base dos erros esperados: a interface mostra a mensagem, sem traceback."""


class ErroSonda(Exception):
    """Erro previsto (configuração, chave, canal, cota), com mensagem pronta para o usuário."""


class CanalNaoEncontrado(ErroSonda):
    """O canal pedido não existe ou não é público."""
