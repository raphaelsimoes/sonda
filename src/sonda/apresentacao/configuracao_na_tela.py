"""O que a tela "Configuração" mostra: os passos, o que falta e o guia do Cloud Console.

Sem NiceGUI, para ser testado sem janela. Nada aqui manda o usuário ao terminal nem a uma pasta.
"""

from dataclasses import dataclass

from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.dominio.validade_do_login import SituacaoDoLogin, StatusDoLogin

GUIA_DO_CLOUD_CONSOLE = [
    "No Google Cloud Console (console.cloud.google.com), crie um projeto e, em APIs e serviços > "
    "Biblioteca, ative a YouTube Data API v3, a YouTube Analytics API e a YouTube Reporting API.",
    "Em APIs e serviços > Credenciais, crie uma Chave de API e copie-a: ela vai no passo 1 abaixo.",
    "Na Tela de permissão OAuth (Google Auth Platform): dê um nome ao app, informe o seu e-mail "
    "de suporte e de contato e escolha o público Externo.",
    "Em Acesso a dados, adicione o escopo https://www.googleapis.com/auth/yt-analytics.readonly.",
    "Em Público-alvo, adicione o seu próprio e-mail em Usuários de teste.",
    "Em Credenciais, crie um ID do cliente OAuth do tipo Aplicativo para computador e baixe o "
    "JSON dele: ele vai no passo 2 abaixo.",
    "Deixe o app em modo de teste. O botão Publicar app fica desabilitado sem páginas públicas, "
    "e não é preciso. Em modo de teste o login vale 7 dias e o Google avisa \"app não verificado\": "
    "clique em Avançado e depois em Acessar.",
]


@dataclass(frozen=True)
class PassoDaConfiguracao:
    nome: str
    pronto: bool
    detalhe: str


def passos_da_configuracao(
    estado: EstadoConfiguracao, login: StatusDoLogin | None = None
) -> list[PassoDaConfiguracao]:
    return [
        PassoDaConfiguracao(
            "Chave da Data API",
            estado.chave,
            "Pronta." if estado.chave else "Cole a chave abaixo e clique em Salvar e testar.",
        ),
        PassoDaConfiguracao("Client OAuth", estado.clientes == 1, _detalhe_do_client(estado.clientes)),
        PassoDaConfiguracao(
            "Login do canal",
            estado.login,
            _detalhe_do_login(login)
            if estado.login
            else "Clique em Entrar com o Google e autorize o app no navegador.",
        ),
    ]


def _detalhe_do_login(status: StatusDoLogin | None) -> str:
    if status is not None and status.situacao is SituacaoDoLogin.VENCIDO:
        return "Feito, mas deve ter vencido (vale 7 dias). Clique em Entrar com o Google de novo."
    if status is not None and status.vence_por_volta_de is not None:
        return (
            "Feito. No modo de teste do Google ele vale 7 dias; "
            f"deve vencer por volta de {status.vence_por_volta_de:%d/%m}."
        )
    return "Feito. No modo de teste do Google ele vale 7 dias; depois é só entrar de novo."


def _detalhe_do_client(clientes: int) -> str:
    if clientes == 1:
        return "Recebido."
    if clientes > 1:
        return "Há mais de um client guardado. Escolha o JSON do que você quer usar para trocar."
    return "Escolha o arquivo JSON do client que você baixou do Google Cloud."


def resumo_da_configuracao(estado: EstadoConfiguracao) -> str:
    faltam = sum(not passo.pronto for passo in passos_da_configuracao(estado))
    if faltam == 0:
        return "Tudo pronto: o app já pode atualizar os dados do canal."
    return "Falta 1 passo." if faltam == 1 else f"Faltam {faltam} passos."


def abrir_na_configuracao(estado: EstadoConfiguracao) -> bool:
    """O app abre direto na Configuração enquanto algo falta."""
    return not estado.tudo_pronto
