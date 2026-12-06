"""A aba "Candidatos": a fila de canais achados na descoberta, para aprovar, adiar ou rejeitar.

Só liga botões aos casos de uso; os textos vêm de `candidatos_na_tela`. Decidir nunca gasta cota.
"""

import webbrowser
from collections.abc import Callable

from nicegui import run, ui

from sonda import composicao
from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import apoio_dos_candidatos
from sonda.apresentacao.nota_na_tela import desenhar_nota
from sonda.apresentacao.candidatos_na_tela import (
    TEXTO_DE_FILA_VAZIA,
    decidir_varios,
    linhas_de_candidatos,
    texto_da_selecao,
)
from sonda.apresentacao.tarefa_na_tela import Desfecho, Progresso, SituacaoDaTarefa, Tarefa, executar_tarefa
from sonda.dominio.candidatos import Decisao

COLUNAS = [
    {"name": "situacao", "label": "Situação", "field": "situacao", "align": "left"},
    {"name": "razao", "label": "Razão", "field": "razao", "align": "right"},
    {"name": "canal", "label": "Canal", "field": "canal", "align": "left"},
    {"name": "video", "label": "Vídeo que chamou a atenção", "field": "video", "align": "left"},
    {"name": "termos", "label": "Termos", "field": "termos", "align": "left"},
    {"name": "endereco", "label": "Endereço", "field": "endereco", "align": "left"},
]


PREFIXO_DO_ENDERECO = "https://youtu.be/"


def abrir_no_navegador(evento) -> None:
    """Botão "Abrir" da linha: o endereço vai para o navegador do sistema (só links de vídeo do YouTube)."""
    endereco = evento.args
    if isinstance(endereco, str) and endereco.startswith(PREFIXO_DO_ENDERECO):
        webbrowser.open(endereco)


def tarefa_decidir(ids: list[str], decisao: Decisao) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        resultado = decidir_varios(
            ids, decisao, composicao.repositorio_candidatos(), composicao.repositorio_lista()
        )
        falhas = []
        if resultado.desconhecidos:
            falhas.append(
                "Não estão entre os candidatos (nada foi feito com eles): " + ", ".join(resultado.desconhecidos)
            )
        return Desfecho(resultado.linhas, falhas)

    return tarefa


def painel_candidatos(ao_mudar_a_lista: Callable[[], None]) -> Callable[[], None]:
    """Desenha a aba e devolve a função que refaz a fila (usada quando a descoberta acha canais).

    `ao_mudar_a_lista` avisa a aba Nicho que a lista de acompanhamento mudou.
    """
    situacao = SituacaoDaTarefa()
    refs: dict = {"tabela": None}

    def selecionados() -> list[str]:
        tabela = refs["tabela"]
        return [linha["canal_id"] for linha in tabela.selected] if tabela else []

    async def decidir(decisao: Decisao) -> None:
        ids = selecionados()
        await run.io_bound(executar_tarefa, tarefa_decidir(ids, decisao), situacao)
        ao_mudar_a_lista()
        fila.refresh()
        mensagem.refresh()
        ajustar_botoes()

    async def rejeitar() -> None:
        confirmacao.close()
        await decidir(Decisao.REJEITADO)

    def pedir_rejeicao() -> None:
        quantos = len(selecionados())
        texto_da_confirmacao.set_text(
            f"Rejeitar {quantos} {'canal' if quantos == 1 else 'canais'} para sempre? "
            "Rejeitado nunca mais volta como candidato (para decidir depois, use Adiar)."
        )
        confirmacao.open()

    with ui.dialog() as confirmacao, ui.card():
        texto_da_confirmacao = ui.label().classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, rejeitar", on_click=rejeitar).props(estilo.PROP_BOTAO_DE_ALERTA)

    apoio, _ = desenhar_cabecalho("Candidatos", "")
    desenhar_nota(
        "Canais achados pela descoberta. Marque as linhas e decida: aprovar põe o canal na lista de "
        "acompanhamento, adiar deixa para depois, rejeitar descarta para sempre. Decidir não gasta cota."
    )

    @ui.refreshable
    def fila() -> None:
        linhas = linhas_de_candidatos(composicao.repositorio_candidatos())
        refs["tabela"] = None
        apoio.set_text(apoio_dos_candidatos(len(linhas)))
        if not linhas:
            ui.label(TEXTO_DE_FILA_VAZIA).classes(estilo.TEXTO_COM_MARGEM)
            return
        tabela = ui.table(
            columns=COLUNAS,
            rows=[vars(linha) for linha in linhas],
            row_key="canal_id",
            selection="multiple",
            on_select=lambda _: ajustar_botoes(),
        ).classes(estilo.TABELA)
        tabela.add_slot("body-cell-situacao", estilo.PROP_CELULA_DA_SITUACAO)
        tabela.add_slot("body-cell-razao", estilo.PROP_CELULA_DA_RAZAO)
        tabela.add_slot("body-cell-termos", estilo.PROP_CELULA_DOS_TERMOS)
        tabela.add_slot("body-cell-endereco", estilo.PROP_CELULA_DO_ENDERECO)
        tabela.on("abrir", abrir_no_navegador)
        refs["tabela"] = tabela

    fila()
    with ui.row().classes(estilo.BARRA_DE_ACAO):
        contagem = ui.label(texto_da_selecao(0)).classes(estilo.CONTAGEM_DA_SELECAO).mark("contagem-da-selecao")
        botao_aprovar = ui.button(
            "Aprovar selecionados", icon="check", on_click=lambda: decidir(Decisao.APROVADO)
        )
        botao_adiar = ui.button("Adiar selecionados", icon="schedule", on_click=lambda: decidir(Decisao.ADIADO)).props(
            estilo.PROP_BOTAO_SECUNDARIO
        )
        botao_rejeitar = ui.button("Rejeitar selecionados", icon="block", on_click=pedir_rejeicao).props(
            estilo.PROP_BOTAO_DE_ALERTA
        )

    @ui.refreshable
    def mensagem() -> None:
        if situacao.erro:
            ui.label(situacao.erro).classes(estilo.ERRO)
        for linha in situacao.resumo:
            ui.label(linha).classes(estilo.TEXTO)
        for linha in situacao.falhas:
            desenhar_nota(linha, alerta=True)

    mensagem()

    def ajustar_botoes() -> None:
        contagem.set_text(texto_da_selecao(len(selecionados())))
        pode = bool(selecionados()) and not situacao.rodando
        for botao in (botao_aprovar, botao_adiar, botao_rejeitar):
            botao.set_enabled(pode)

    ajustar_botoes()
    ui.timer(0.5, ajustar_botoes)
    return fila.refresh
