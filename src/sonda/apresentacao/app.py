"""Janela do app (Fase 2): NiceGUI em modo nativo. Só liga a tela aos casos de uso da Fase 1."""

import os
from pathlib import Path

from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.atualizar_canal import atualizar_canal
from sonda.aplicacao.completar_canal import completar_canal
from sonda.aplicacao.gerar_relatorio_canal import gerar_relatorio_canal
from sonda.aplicacao.montar_relatorio_canal import montar_relatorio_canal
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.apresentacao.tarefa_na_tela import (
    TEXTO_DA_CONFIRMACAO,
    Desfecho,
    Progresso,
    SituacaoDaTarefa,
    desfecho_da_atualizacao,
    desfecho_do_relatorio,
    desfecho_do_tentar_de_novo,
    executar_tarefa,
)
from sonda.apresentacao.tela_meu_canal import FiltroDeTipo, montar_tela
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_canal import RelatorioCanal

DIAS_DO_PERIODO = 28
LINHAS_DE_ANDAMENTO = 6
COLUNAS = [
    {"name": "titulo", "label": "Vídeo", "field": "titulo", "align": "left"},
    {"name": "tipo", "label": "Tipo", "field": "tipo", "align": "left"},
    {"name": "impressoes", "label": "Impressões", "field": "impressoes", "align": "right"},
    {"name": "ctr", "label": "CTR", "field": "ctr", "align": "right"},
    {"name": "views", "label": "Views", "field": "views", "align": "right"},
    {"name": "retencao", "label": "Retenção", "field": "retencao", "align": "right"},
]
AVISO_SEM_DADOS = "Ainda não há dados do canal guardados. Clique em Atualizar para baixar."


def carregar_relatorio() -> RelatorioCanal:
    """Lê só o que já está guardado (1 unidade da Data API para os títulos)."""
    return montar_relatorio_canal(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        DIAS_DO_PERIODO,
        composicao.agora().astimezone(),
        composicao.limite_poucos_dados(),
    )


def _texto_do_erro(erro: Exception) -> str | None:
    if isinstance(erro, SemAlcanceGuardado):
        return AVISO_SEM_DADOS
    if isinstance(erro, ErroSonda):
        return str(erro)
    return composicao.explicar_erro_de_rede(erro)


def _tarefa_atualizar(progresso: Progresso) -> Desfecho:
    resultado = atualizar_canal(
        composicao.relatorios_em_lote(),
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        DIAS_DO_PERIODO,
        progresso,
    )
    return desfecho_da_atualizacao(resultado)


def _tarefa_tentar_de_novo(progresso: Progresso) -> Desfecho:
    resultado = completar_canal(
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        DIAS_DO_PERIODO,
        progresso,
    )
    return desfecho_do_tentar_de_novo(resultado)


def _tarefa_gerar_relatorio(progresso: Progresso) -> Desfecho:
    resultado = gerar_relatorio_canal(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        composicao.gravador_do_relatorio_do_canal(),
        DIAS_DO_PERIODO,
        composicao.agora().astimezone(),
        composicao.limite_poucos_dados(),
    )
    return desfecho_do_relatorio(resultado)


def abrir_pasta(pasta: Path) -> None:
    """Abre a pasta no Explorador de Arquivos (o app só roda no Windows)."""
    os.startfile(pasta)


def _tarefa_entrar_de_novo(progresso: Progresso) -> Desfecho:
    progresso("Abrindo o navegador: entre na conta do Google do canal e autorize.")
    composicao.fazer_login()
    return Desfecho(["Login feito. Ele vale por 7 dias; depois é só entrar de novo."], [])


def _pagina() -> None:
    situacao = SituacaoDaTarefa()
    saida = SituacaoDaTarefa()  # o relatório tem a própria situação: não apaga o resumo da atualização
    dados: dict = {"relatorio": None, "erro": None, "filtro": FiltroDeTipo.TODOS}

    def recarregar() -> None:
        try:
            dados["relatorio"], dados["erro"] = carregar_relatorio(), None
        except Exception as erro:  # a tela nunca mostra traceback: só a mensagem em português
            texto = _texto_do_erro(erro)
            if texto is None:
                raise
            dados["relatorio"], dados["erro"] = None, texto

    async def rodar(tarefa) -> None:
        await run.io_bound(executar_tarefa, tarefa, situacao)
        await run.io_bound(recarregar)
        conteudo.refresh()
        situacao_na_tela()

    async def gerar_relatorio() -> None:
        await run.io_bound(executar_tarefa, _tarefa_gerar_relatorio, saida)
        saida_na_tela.refresh()

    async def confirmar_atualizacao() -> None:
        confirmacao.close()
        await rodar(_tarefa_atualizar)

    recarregar()
    ui.label("Sonda · Meu canal").classes("text-h5")

    with ui.dialog() as confirmacao, ui.card():
        ui.label(TEXTO_DA_CONFIRMACAO).classes("max-w-md")
        with ui.row().classes("justify-end w-full"):
            ui.button("Cancelar", on_click=confirmacao.close).props("flat")
            ui.button("Sim, atualizar", on_click=confirmar_atualizacao)

    with ui.row().classes("items-center"):
        botao_atualizar = ui.button("Atualizar", icon="refresh", on_click=confirmacao.open)
        botao_tentar = ui.button("Tentar de novo só o que falhou", on_click=lambda: rodar(_tarefa_tentar_de_novo))
        botao_login = ui.button("Entrar de novo", icon="login", on_click=lambda: rodar(_tarefa_entrar_de_novo))
        botao_login.props("color=negative")
        botao_relatorio = ui.button("Gerar relatório", icon="description", on_click=gerar_relatorio)
        botao_pasta = ui.button(
            "Abrir pasta dos relatórios", icon="folder_open", on_click=lambda: abrir_pasta(saida.pasta)
        ).props("flat")
        carregando = ui.spinner(size="md")

    @ui.refreshable
    def situacao_na_tela() -> None:
        if situacao.rodando:
            for linha in situacao.andamento[-LINHAS_DE_ANDAMENTO:]:
                ui.label(linha).classes("text-caption text-grey-7")
        if situacao.erro:
            ui.label(situacao.erro).classes("text-body1 text-negative")
        for linha in situacao.resumo:
            ui.label(linha).classes("text-body2")
        if situacao.falhas:
            ui.label(f"{len(situacao.falhas)} tipo(s) de falha; dá para tentar de novo só o que falhou:").classes(
                "text-body2 text-warning"
            )
            for linha in situacao.falhas:
                ui.label(f"· {linha}").classes("text-caption text-warning")

    @ui.refreshable
    def saida_na_tela() -> None:
        if saida.erro:
            ui.label(saida.erro).classes("text-body1 text-negative")
        for linha in saida.resumo:
            ui.label(linha).classes("text-body2")

    def ajustar_botoes() -> None:
        ocupado = situacao.rodando or saida.rodando
        for botao in (botao_atualizar, botao_tentar, botao_login, botao_relatorio):
            botao.set_enabled(not ocupado)
        botao_tentar.set_visibility(situacao.pode_tentar_de_novo)
        botao_login.set_visibility(situacao.precisa_de_login)
        botao_pasta.set_visibility(saida.pasta is not None)
        carregando.set_visibility(ocupado)
        if situacao.rodando:
            situacao_na_tela.refresh()

    situacao_na_tela()
    saida_na_tela()
    ui.timer(0.5, ajustar_botoes)
    ajustar_botoes()

    @ui.refreshable
    def conteudo() -> None:
        if dados["erro"]:
            ui.label(dados["erro"]).classes("text-body1 q-mt-md")
            return
        tela = montar_tela(dados["relatorio"], dados["filtro"])
        ui.label(tela.estado).classes("text-subtitle1")
        for aviso in tela.avisos:
            ui.label(aviso).classes("text-caption text-grey-7")
        if tela.mensagem_vazia:
            ui.label(tela.mensagem_vazia).classes("text-body1 q-mt-md")
        else:
            ui.table(columns=COLUNAS, rows=[vars(l) for l in tela.linhas], row_key="titulo").classes("w-full")

    def mudar_filtro(evento) -> None:
        dados["filtro"] = FiltroDeTipo(evento.value)
        conteudo.refresh()

    ui.toggle([f.value for f in FiltroDeTipo], value=FiltroDeTipo.TODOS.value, on_change=mudar_filtro)
    conteudo()


def abrir() -> int:
    ui.page("/")(_pagina)
    ui.run(native=True, title="Sonda", window_size=(1100, 720), reload=False, show=False)
    return 0
