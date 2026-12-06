"""A aba "Descobrir": busca canais candidatos pelas palavras-chave (gasta a cota de BUSCA).

Só liga campos e botões aos casos de uso; os textos e a conta vêm de `descobrir_na_tela`. O plano
(quanto vai gastar e quanto resta hoje) aparece sempre, sem chamar a API, e a busca só roda depois
de uma confirmação que repete o custo. O que não cabe no saldo de hoje fica bloqueado.
"""

from collections.abc import Callable

from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.controlar_cota_busca import buscas_disponiveis
from sonda.aplicacao.descobrir_candidatos import descobrir_candidatos
from sonda.aplicacao.gerenciar_palavras import listar_palavras
from sonda.aplicacao.planejar_busca import planejar_busca
from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import APOIO_DO_DESCOBRIR
from sonda.apresentacao.nota_na_tela import desenhar_nota
from sonda.apresentacao.descobrir_na_tela import (
    JANELA_MESES_PADRAO,
    TODOS_OS_IDIOMAS,
    ULTIMOS_MESES_PADRAO,
    OpcoesDaBusca,
    PlanoDaTela,
    linhas_do_resultado,
    montar_plano,
    opcoes_da_tela,
    texto_da_confirmacao,
)
from sonda.apresentacao.tarefa_na_tela import Desfecho, Progresso, SituacaoDaTarefa, Tarefa, executar_tarefa
from sonda.dominio.erros import ErroSonda
from sonda.dominio.janelas import janelas_recentes
from sonda.dominio.palavras import Idioma


def _saldo_de_hoje() -> tuple[int, int, float]:
    """(buscas que ainda cabem hoje, limite diário, margem): só leitura local, sem rede."""
    cota = composicao.configuracao().cota
    disponiveis = buscas_disponiveis(
        composicao.registro_consumo(), cota.limite_buscas_dia, cota.margem_seguranca, composicao.agora()
    )
    return disponiveis, cota.limite_buscas_dia, cota.margem_seguranca


def plano_para(opcoes: OpcoesDaBusca) -> PlanoDaTela:
    """O plano, ou um plano bloqueado com a mensagem se a configuração ou o registro não puderem ser lidos."""
    try:
        return _plano(opcoes)
    except ErroSonda as erro:
        return PlanoDaTela(0, "", str(erro))


def _plano(opcoes: OpcoesDaBusca) -> PlanoDaTela:
    disponiveis, limite, margem = _saldo_de_hoje()
    palavras = listar_palavras(composicao.repositorio_palavras())
    return montar_plano(opcoes, palavras, disponiveis, limite, margem, composicao.agora().date())


def tarefa_descobrir(opcoes: OpcoesDaBusca) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        palavras = listar_palavras(composicao.repositorio_palavras(), opcoes.idioma)
        agora = composicao.agora()
        janelas = janelas_recentes(agora.date(), opcoes.ultimos_meses, opcoes.janela_meses)
        disponiveis, _, _ = _saldo_de_hoje()
        planejar_busca(palavras, janelas, disponiveis).exigir_que_caiba()  # confere de novo, na hora de gastar
        progresso("Buscando canais pelas palavras-chave (usa a cota de busca)...")
        resultado = descobrir_candidatos(
            fonte_busca=composicao.fonte_de_busca(),
            fonte_candidatos=composicao.fonte_de_candidatos(),
            candidatos=composicao.repositorio_candidatos(),
            lista=composicao.repositorio_lista(),
            palavras=palavras,
            janelas=janelas,
            buscas_disponiveis=disponiveis,
            idade_minima_dias=composicao.configuracao().limiares.idade_minima_dias,
            agora=agora,
            minimo_termos=opcoes.minimo_termos,
        )
        return Desfecho(linhas_do_resultado(resultado), [])

    return tarefa


def painel_descobrir(ao_achar_candidatos: Callable[[], None]) -> None:
    """Desenha a aba; `ao_achar_candidatos` avisa a aba Candidatos que a fila mudou."""
    situacao = SituacaoDaTarefa()
    estado: dict = {"ultimo_plano": None, "opcoes": None}

    def ler_opcoes() -> OpcoesDaBusca | str:
        return opcoes_da_tela(periodo.value, janela.value, idioma.value, minimo.value)

    async def buscar() -> None:
        confirmacao.close()
        opcoes = ler_opcoes()
        if isinstance(opcoes, str):
            return
        await run.io_bound(executar_tarefa, tarefa_descobrir(opcoes), situacao)
        ao_achar_candidatos()
        resultado_na_tela.refresh()
        plano_na_tela.refresh()
        ajustar()

    def pedir_confirmacao() -> None:
        opcoes = ler_opcoes()
        if isinstance(opcoes, str):
            return
        plano = plano_para(opcoes)
        if not plano.cabe:
            return
        texto_da_busca.set_text(texto_da_confirmacao(plano))
        confirmacao.open()

    with ui.dialog() as confirmacao, ui.card():
        texto_da_busca = ui.label().classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, buscar", on_click=buscar)

    desenhar_cabecalho("Descobrir", APOIO_DO_DESCOBRIR)
    desenhar_nota(
        "A descoberta busca canais do nicho pelas suas palavras-chave. É a única parte que gasta a cota de "
        "busca do YouTube (100 por dia). Os canais achados vão para a aba Candidatos.",
        alerta=True,
    )
    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("Parâmetros da busca").classes(estilo.TITULO_DO_CARTAO)
        with ui.row().classes(estilo.LINHA_DE_CAMPOS):
            periodo = ui.number("Período, em meses", value=ULTIMOS_MESES_PADRAO, precision=0).classes(
                estilo.CAMPO_MEDIO
            )
            periodo.mark("periodo-em-meses")
            janela = ui.number(
                "Tamanho de cada janela, em meses", value=JANELA_MESES_PADRAO, precision=0
            ).classes(estilo.CAMPO_MEDIO)
            minimo = ui.number("Mínimo de termos em que o canal apareceu", value=1, precision=0).classes(
                estilo.CAMPO_MEDIO
            )
        idioma = ui.toggle([TODOS_OS_IDIOMAS, *[i.value for i in Idioma]], value=TODOS_OS_IDIOMAS).classes(
            estilo.FILTRO
        )

    @ui.refreshable
    def plano_na_tela() -> None:
        opcoes = ler_opcoes()
        if isinstance(opcoes, str):
            ui.label(opcoes).classes(estilo.ERRO)
            estado["cabe"] = False
            return
        plano = plano_para(opcoes)
        estado["cabe"] = plano.cabe
        with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
            ui.label("Plano de hoje").classes(estilo.TITULO_DO_CARTAO)
            if plano.numeros:
                with ui.element("div").classes(estilo.GRADE_DE_CARTOES):
                    for nome, valor in plano.numeros:
                        with ui.column():
                            ui.label(nome).classes(estilo.NUMERO_ROTULO)
                            ui.label(valor).classes(estilo.NUMERO_VALOR)
                ui.linear_progress(value=plano.fracao_do_saldo, show_value=False).props(estilo.PROP_BARRA)
            if plano.texto:
                ui.label(plano.texto).classes(estilo.DISCRETO)
            if plano.bloqueio:
                ui.label(plano.bloqueio).classes(estilo.ERRO)

    plano_na_tela()
    with ui.row().classes(estilo.LINHA_CENTRALIZADA):
        botao = ui.button("Descobrir candidatos", icon="travel_explore", on_click=pedir_confirmacao)
        carregando = ui.spinner(size=estilo.TAMANHO_DO_SPINNER)

    @ui.refreshable
    def resultado_na_tela() -> None:
        if situacao.rodando:
            for linha in situacao.andamento[-4:]:
                ui.label(linha).classes(estilo.DISCRETO)
        if situacao.erro:
            ui.label(situacao.erro).classes(estilo.ERRO)
        for linha in situacao.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    resultado_na_tela()

    def ajustar() -> None:
        botao.set_enabled(bool(estado.get("cabe")) and not situacao.rodando)
        carregando.set_visibility(situacao.rodando)
        if situacao.rodando:
            resultado_na_tela.refresh()

    def reavaliar() -> None:
        """Refaz o plano quando algo mudou (campo, palavra cadastrada, buscas gastas)."""
        opcoes = ler_opcoes()
        chave = opcoes if isinstance(opcoes, str) else (opcoes, plano_para(opcoes).texto)
        if chave != estado["ultimo_plano"]:
            estado["ultimo_plano"] = chave
            plano_na_tela.refresh()
        ajustar()

    ajustar()
    ui.timer(0.5, reavaliar)
