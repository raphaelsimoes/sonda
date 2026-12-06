"""A faixa no topo do conteúdo, em todas as telas, quando o login deve vencer (estimativa).

A regra e os textos vêm de `dominio.validade_do_login` e `login_na_tela`; o botão faz a mesma
coisa que "Entrar de novo" (a tarefa de login da Configuração).
"""

from collections.abc import Callable

from nicegui import run, ui

from sonda import composicao
from sonda.apresentacao import estilo
from sonda.apresentacao.login_na_tela import texto_da_faixa_do_login
from sonda.apresentacao.painel_configuracao import tarefa_entrar
from sonda.apresentacao.tarefa_na_tela import SituacaoDaTarefa, executar_tarefa

SEGUNDOS_ENTRE_CONFERENCIAS = 600  # a faixa aparece sozinha se o app ficar aberto até perto do vencimento


def painel_faixa_do_login(ao_entrar: Callable[[], None]) -> Callable[[], None]:
    """Desenha a faixa (quando cabe) e devolve a função que a refaz; `ao_entrar` roda após um login feito."""
    situacao = SituacaoDaTarefa()

    async def entrar() -> None:
        await run.io_bound(executar_tarefa, tarefa_entrar, situacao)
        faixa.refresh()
        if not situacao.erro:
            ao_entrar()

    @ui.refreshable
    def faixa() -> None:
        texto = texto_da_faixa_do_login(composicao.status_do_login())
        if texto is None and not situacao.erro:
            return
        with ui.row().classes(estilo.FAIXA_DO_LOGIN).mark("faixa-do-login"):
            ui.icon("warning")
            ui.label(situacao.erro or texto)
            ui.button("Entrar de novo", icon="login", on_click=entrar).props(estilo.PROP_BOTAO_SECUNDARIO).mark(
                "entrar-de-novo-da-faixa"
            )

    faixa()
    ui.timer(SEGUNDOS_ENTRE_CONFERENCIAS, faixa.refresh)
    return faixa.refresh
