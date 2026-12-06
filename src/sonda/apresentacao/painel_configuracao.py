"""A aba "Configuração" da janela: chave, client, login e ativação de impressões e CTR.

Só liga botões aos casos de uso; os textos vêm de `configuracao_na_tela` e `tarefa_na_tela`.
"""

from nicegui import events, run, ui

from sonda import composicao
from sonda.aplicacao.ativar_relatorio_alcance import ativar_relatorio_de_alcance
from sonda.aplicacao.configurar_app import importar_cliente, salvar_chave
from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import apoio_da_configuracao
from sonda.apresentacao.configuracao_na_tela import (
    GUIA_DO_CLOUD_CONSOLE,
    passos_da_configuracao,
)
from sonda.apresentacao.tarefa_na_tela import (
    Desfecho,
    Progresso,
    SituacaoDaTarefa,
    Tarefa,
    executar_tarefa,
)


def tarefa_salvar_chave(chave: str) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        progresso("Conferindo a chave na Data API (1 unidade de cota)...")
        salvar_chave(chave, composicao.conferidor_de_chave(), composicao.guarda_de_segredos())
        return Desfecho(["Chave conferida e salva."], [])

    return tarefa


def tarefa_importar_cliente(conteudo: str, substituir: bool) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        importar_cliente(conteudo, composicao.guarda_de_segredos(), substituir)
        return Desfecho(["Client OAuth recebido. Agora clique em Entrar com o Google."], [])

    return tarefa


def tarefa_entrar(progresso: Progresso) -> Desfecho:
    progresso("Abrindo o navegador: entre na conta do Google do canal e autorize.")
    progresso('Se o Google disser "app não verificado": Avançado e depois Acessar.')
    composicao.fazer_login()
    return Desfecho(["Login feito. Ele vale por 7 dias; depois é só entrar de novo."], [])


def tarefa_ativar_alcance(progresso: Progresso) -> Desfecho:
    progresso("Pedindo ao YouTube o relatório diário de impressões e CTR...")
    resultado = ativar_relatorio_de_alcance(composicao.relatorios_em_lote())
    if resultado.criado:
        return Desfecho(
            ["Ativado. O YouTube leva até 24 horas para gerar o primeiro relatório; só então "
             "Atualizar traz impressões e CTR."],
            [],
        )
    return Desfecho(["Já estava ativado: nada a fazer."], [])


def painel_configuracao() -> None:
    """Desenha a aba dentro do contêiner atual."""
    situacao = SituacaoDaTarefa()
    pendente: dict[str, str] = {}

    async def rodar(tarefa: Tarefa) -> None:
        await run.io_bound(executar_tarefa, tarefa, situacao)
        atualizar_apoio()
        marca.refresh()
        mensagem.refresh()
        ajustar_botoes()

    async def receber_arquivo(evento: events.UploadEventArguments) -> None:
        conteudo = await evento.file.text()
        envio.reset()
        if composicao.guarda_de_segredos().quantos_clientes() > 0:
            pendente["conteudo"] = conteudo
            troca.open()
            return
        await rodar(tarefa_importar_cliente(conteudo, False))

    async def confirmar_troca() -> None:
        troca.close()
        await rodar(tarefa_importar_cliente(pendente.pop("conteudo"), True))

    def cancelar_troca() -> None:
        pendente.clear()
        troca.close()

    with ui.dialog() as troca, ui.card():
        ui.label(
            "Já existe um client guardado. Trocar pelo arquivo que você escolheu? O antigo fica "
            "arquivado, não é apagado, e será preciso entrar de novo com o Google."
        ).classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=cancelar_troca).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, trocar", on_click=confirmar_troca)

    apoio, _ = desenhar_cabecalho("Configuração", apoio_da_configuracao(composicao.estado_da_configuracao()))
    with ui.expansion("Como criar a chave e o client no Google Cloud", icon="help").classes(estilo.LARGURA_TOTAL):
        for numero, texto in enumerate(GUIA_DO_CLOUD_CONSOLE, start=1):
            ui.label(f"{numero}. {texto}").classes(estilo.TEXTO)

    def atualizar_apoio() -> None:
        apoio.set_text(apoio_da_configuracao(composicao.estado_da_configuracao()))

    @ui.refreshable
    def marca(indice: int) -> None:
        """A marca de concluído (ou pendente) e o que falta no passo; o passo 4 não tem estado a marcar."""
        passo = passos_da_configuracao(composicao.estado_da_configuracao(), composicao.status_do_login())[indice]
        with ui.row().classes(estilo.LINHA_CENTRALIZADA):
            ui.icon("check_circle" if passo.pronto else "radio_button_unchecked").props(
                estilo.PROP_ICONE_PRONTO if passo.pronto else estilo.PROP_ICONE_PENDENTE
            )
            ui.label(passo.detalhe).classes(estilo.DISCRETO)

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("1. Chave da Data API").classes(estilo.TITULO_DO_CARTAO)
        marca(0)
        campo = ui.input("Cole a chave aqui", password=True, password_toggle_button=True).classes(
            estilo.CAMPO_LARGO
        )
        ui.label("Salvar e testar faz 1 consulta à Data API (1 unidade de cota).").classes(estilo.DISCRETO)
        botao_chave = ui.button(
            "Salvar e testar", icon="vpn_key", on_click=lambda: rodar(tarefa_salvar_chave(campo.value or ""))
        )

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("2. Client OAuth").classes(estilo.TITULO_DO_CARTAO)
        marca(1)
        envio = (
            ui.upload(
                label="Arraste o arquivo JSON do client para cá ou clique para escolher",
                auto_upload=True,
                max_files=1,
                on_upload=receber_arquivo,
            )
            .props(estilo.PROP_ENVIO_DE_JSON)
            .classes(estilo.AREA_DE_ENVIO)
        )

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("3. Login do canal").classes(estilo.TITULO_DO_CARTAO)
        marca(2)
        botao_login = ui.button("Entrar com o Google", icon="login", on_click=lambda: rodar(tarefa_entrar))

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("4. Impressões e CTR").classes(estilo.TITULO_DO_CARTAO)
        ui.label(
            "Pede ao YouTube o relatório diário de impressões e CTR. Só é preciso uma vez, e vale "
            "fazer logo no começo, porque os dados só passam a existir depois disso."
        ).classes(estilo.DISCRETO)
        botao_ativar = ui.button(
            "Ativar impressões e CTR", icon="bolt", on_click=lambda: rodar(tarefa_ativar_alcance)
        )

    @ui.refreshable
    def mensagem() -> None:
        if situacao.rodando:
            for linha in situacao.andamento[-4:]:
                ui.label(linha).classes(estilo.DISCRETO)
        if situacao.erro:
            ui.label(situacao.erro).classes(estilo.ERRO_COM_MARGEM)
        for linha in situacao.resumo:
            ui.label(linha).classes(estilo.SUCESSO_COM_MARGEM)

    mensagem()

    def ajustar_botoes() -> None:
        estado = composicao.estado_da_configuracao()
        livre = not situacao.rodando
        botao_chave.set_enabled(livre)
        botao_login.set_enabled(livre and estado.clientes == 1)
        botao_ativar.set_enabled(livre and estado.login)

    def acompanhar() -> None:
        ajustar_botoes()
        if situacao.rodando:
            mensagem.refresh()

    ajustar_botoes()
    ui.timer(0.5, acompanhar)
