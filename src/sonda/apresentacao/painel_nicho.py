"""A aba "Nicho" da janela: lista de acompanhamento e outliers dos canais dela.

Só liga botões aos casos de uso; os textos vêm de `tela_nicho` e `tarefa_na_tela`. Abrir a aba
não gasta cota: a leitura dos canais só acontece depois de "Ver outliers" e da confirmação.
"""

from collections.abc import Callable
from pathlib import Path

from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.aplicacao.gerenciar_lista import listar_canais
from sonda.apresentacao import estilo
from sonda.apresentacao.tarefa_na_tela import Desfecho, Progresso, SituacaoDaTarefa, Tarefa, executar_tarefa
from sonda.apresentacao.tela_meu_canal import FiltroDeTipo
from sonda.apresentacao.tela_nicho import montar_tela_nicho, texto_da_confirmacao
from sonda.dominio.modelos import Canal, Outlier
from sonda.dominio.relatorio import RelatorioOutliers

COLUNAS = [
    {"name": "razao", "label": "Razão", "field": "razao", "align": "right"},
    {"name": "tipo", "label": "Tipo", "field": "tipo", "align": "left"},
    {"name": "views", "label": "Views", "field": "views", "align": "right"},
    {"name": "data", "label": "Publicado", "field": "data", "align": "left"},
    {"name": "canal", "label": "Canal", "field": "canal", "align": "left"},
    {"name": "titulo", "label": "Vídeo", "field": "titulo", "align": "left"},
]
COLUNAS_DA_LISTA = [
    {"name": "nome", "label": "Canal", "field": "nome", "align": "left"},
    {"name": "id", "label": "ID", "field": "id", "align": "left"},
]


def _plural(quantos: int, singular: str, plural: str) -> str:
    return f"{quantos} {singular if quantos == 1 else plural}"


def tarefa_ver_outliers(canais: list[Canal], dados: dict) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        progresso(f"Lendo {_plural(len(canais), 'canal', 'canais')} na Data API...")
        outliers = calcular_outliers(
            composicao.fonte_de_videos(),
            [canal.id for canal in canais],
            composicao.configuracao().limiares,
            composicao.agora(),
        )
        dados["outliers"], dados["lidos_em"] = outliers, composicao.agora()
        return Desfecho(
            [f"{_plural(len(outliers), 'outlier', 'outliers')} em {_plural(len(canais), 'canal', 'canais')}."], []
        )

    return tarefa


def tarefa_gerar_relatorio(canais: list[Canal], dados: dict) -> Tarefa:
    """Grava o que já foi lido: não volta à API, então não gasta cota de novo."""

    def tarefa(progresso: Progresso) -> Desfecho:
        outliers: list[Outlier] = dados["outliers"]
        relatorio = RelatorioOutliers(
            dados["lidos_em"].astimezone(), composicao.configuracao().limiares, canais, outliers
        )
        caminhos = composicao.gravador_de_relatorios().gravar_outliers(relatorio)
        rotulo = _plural(len(outliers), "outlier", "outliers")
        linhas = [f"Relatório de outliers gerado ({rotulo})."] + [Path(c).name for c in caminhos]
        return Desfecho(linhas, [], pasta=Path(caminhos[0]).parent if caminhos else None)

    return tarefa


def painel_nicho(abrir_pasta: Callable[[Path], None]) -> None:
    """Desenha a aba dentro do contêiner atual."""
    canais = listar_canais(composicao.repositorio_lista())
    dados: dict = {"outliers": None, "lidos_em": None, "filtro": FiltroDeTipo.TODOS}
    leitura, saida = SituacaoDaTarefa(), SituacaoDaTarefa()

    async def ver_outliers() -> None:
        confirmacao.close()
        await run.io_bound(executar_tarefa, tarefa_ver_outliers(canais, dados), leitura)
        conteudo.refresh()
        situacao_na_tela.refresh()
        ajustar_botoes()

    async def gerar_relatorio() -> None:
        await run.io_bound(executar_tarefa, tarefa_gerar_relatorio(canais, dados), saida)
        saida_na_tela.refresh()

    with ui.dialog() as confirmacao, ui.card():
        ui.label(texto_da_confirmacao(len(canais))).classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, ler os canais", on_click=ver_outliers)

    ui.label(montar_tela_nicho(canais, None, FiltroDeTipo.TODOS).resumo_da_lista).classes(estilo.SUBTITULO)
    if canais:
        with ui.expansion("Canais da lista", icon="list").classes(estilo.LARGURA_TOTAL):
            ui.table(
                columns=COLUNAS_DA_LISTA, rows=[{"nome": c.nome, "id": c.id} for c in canais], row_key="id"
            ).classes(estilo.LARGURA_TOTAL)

    with ui.row().classes(estilo.LINHA_CENTRALIZADA):
        botao_ver = ui.button("Ver outliers", icon="insights", on_click=confirmacao.open)
        botao_relatorio = ui.button("Gerar relatório de outliers", icon="description", on_click=gerar_relatorio)
        botao_pasta = ui.button(
            "Abrir pasta dos relatórios", icon="folder_open", on_click=lambda: abrir_pasta(saida.pasta)
        ).props(estilo.PROP_BOTAO_SECUNDARIO)
        carregando = ui.spinner(size=estilo.TAMANHO_DO_SPINNER)

    @ui.refreshable
    def situacao_na_tela() -> None:
        if leitura.rodando:
            for linha in leitura.andamento[-4:]:
                ui.label(linha).classes(estilo.DISCRETO)
        if leitura.erro:
            ui.label(leitura.erro).classes(estilo.ERRO)
        for linha in leitura.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    @ui.refreshable
    def saida_na_tela() -> None:
        if saida.erro:
            ui.label(saida.erro).classes(estilo.ERRO)
        for linha in saida.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    def ajustar_botoes() -> None:
        ocupado = leitura.rodando or saida.rodando
        botao_ver.set_enabled(bool(canais) and not ocupado)
        botao_relatorio.set_enabled(dados["outliers"] is not None and not ocupado)
        botao_pasta.set_visibility(saida.pasta is not None)
        carregando.set_visibility(ocupado)
        if leitura.rodando:
            situacao_na_tela.refresh()

    @ui.refreshable
    def conteudo() -> None:
        tela = montar_tela_nicho(canais, dados["outliers"], dados["filtro"])
        if tela.mensagem_vazia:
            ui.label(tela.mensagem_vazia).classes(estilo.TEXTO_COM_MARGEM)
        if dados["outliers"] is not None and (tela.linhas or dados["filtro"] is not FiltroDeTipo.TODOS):
            ui.toggle([f.value for f in FiltroDeTipo], value=dados["filtro"].value, on_change=mudar_filtro)
        if tela.linhas:
            ui.table(columns=COLUNAS, rows=[vars(l) for l in tela.linhas], row_key="video_id").classes(
                estilo.LARGURA_TOTAL
            )

    def mudar_filtro(evento) -> None:
        dados["filtro"] = FiltroDeTipo(evento.value)
        conteudo.refresh()

    situacao_na_tela()
    saida_na_tela()
    conteudo()
    ui.timer(0.5, ajustar_botoes)
    ajustar_botoes()
