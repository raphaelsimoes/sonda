"""A aba "Nicho" da janela: lista de acompanhamento e outliers dos canais dela.

Só liga botões aos casos de uso; os textos vêm de `tela_nicho` e `tarefa_na_tela`. Abrir a aba
não gasta cota: a leitura dos canais só acontece depois de "Ver outliers" e da confirmação.
"""

from collections.abc import Callable
from pathlib import Path

from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.gerar_relatorio import ler_outliers
from sonda.aplicacao.gerenciar_lista import listar_canais
from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import apoio_do_nicho
from sonda.apresentacao.nota_na_tela import desenhar_nota
from sonda.apresentacao.lista_na_tela import (
    TEXTO_DO_CUSTO_DE_ADICIONAR,
    adicionar_varios,
    linhas_do_resultado,
    remover_varios,
    separar_ids,
)
from sonda.apresentacao.tarefa_na_tela import Desfecho, Progresso, SituacaoDaTarefa, Tarefa, executar_tarefa
from sonda.apresentacao.tela_meu_canal import FiltroDeTipo
from sonda.apresentacao.tela_nicho import montar_tela_nicho, texto_da_confirmacao
from sonda.dominio.erros import ErroSonda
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
        leitura = ler_outliers(
            composicao.fonte_de_videos(),
            canais,
            composicao.configuracao().limiares,
            composicao.agora(),
            composicao.repositorio_leitura_outliers(),  # a leitura nova substitui a guardada
        )
        _guardar_na_memoria(dados, leitura)
        outliers = leitura.outliers
        return Desfecho(
            [f"{_plural(len(outliers), 'outlier', 'outliers')} em {_plural(len(canais), 'canal', 'canais')}."], []
        )

    return tarefa


def tarefa_gerar_relatorio(canais: list[Canal], dados: dict) -> Tarefa:
    """Grava o que já foi lido: não volta à API, então não gasta cota de novo."""

    def tarefa(progresso: Progresso) -> Desfecho:
        outliers: list[Outlier] = dados["outliers"]
        relatorio = RelatorioOutliers(
            dados["lidos_em"].astimezone(), dados["limiares"], dados["canais_lidos"], outliers
        )
        caminhos = composicao.gravador_de_relatorios().gravar_outliers(relatorio)
        rotulo = _plural(len(outliers), "outlier", "outliers")
        linhas = [f"Relatório de outliers gerado ({rotulo})."] + [Path(c).name for c in caminhos]
        return Desfecho(linhas, [], pasta=Path(caminhos[0]).parent if caminhos else None)

    return tarefa


TEXTO_SEM_ID = "Cole o ID do canal (começa com UC)."


def tarefa_adicionar_canais(ids: list[str]) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        if not ids:
            raise ErroSonda(TEXTO_SEM_ID)
        progresso(f"Conferindo {_plural(len(ids), 'canal', 'canais')} na Data API...")
        resultado = adicionar_varios(ids, composicao.repositorio_lista(), composicao.fonte_de_canais())
        linhas = linhas_do_resultado(resultado, "Adicionado", "Nenhum canal foi adicionado.")
        if resultado.canais:
            linhas.append("Canais novos só entram nos outliers depois de Ver outliers.")
        return Desfecho(linhas, [])

    return tarefa


def tarefa_remover_canais(ids: list[str]) -> Tarefa:
    def tarefa(progresso: Progresso) -> Desfecho:
        resultado = remover_varios(ids, composicao.repositorio_lista())
        return Desfecho(linhas_do_resultado(resultado, "Removido", "Nenhum canal foi removido."), [])

    return tarefa


def _guardar_na_memoria(dados: dict, leitura: RelatorioOutliers | None) -> None:
    dados["outliers"] = None if leitura is None else leitura.outliers
    dados["lidos_em"] = None if leitura is None else leitura.gerado_em
    dados["canais_lidos"] = None if leitura is None else leitura.canais
    dados["limiares"] = None if leitura is None else leitura.limiares


def estado_do_nicho() -> dict:
    """Os outliers lidos, compartilhados entre as abas que os usam (Nicho, Palavras-chave e Ajuda da IA).

    Já nasce com a última leitura guardada no banco (se houver): abrir o app nunca lê nada na API.
    """
    dados = {"filtro": FiltroDeTipo.TODOS}
    _guardar_na_memoria(dados, composicao.repositorio_leitura_outliers().carregar())
    return dados


def painel_nicho(abrir_pasta: Callable[[Path], None], dados: dict | None = None) -> Callable[[], None]:
    """Desenha a aba e devolve a função que a refaz quando a lista mudou fora dela (ex.: aprovar candidato)."""
    canais = listar_canais(composicao.repositorio_lista())
    dados = estado_do_nicho() if dados is None else dados
    leitura, saida, edicao = SituacaoDaTarefa(), SituacaoDaTarefa(), SituacaoDaTarefa()
    refs: dict = {}

    async def ver_outliers() -> None:
        confirmacao.close()
        await run.io_bound(executar_tarefa, tarefa_ver_outliers(canais, dados), leitura)
        conteudo.refresh()
        situacao_na_tela.refresh()
        ajustar_botoes()

    async def mudar_a_lista(tarefa: Tarefa) -> None:
        await run.io_bound(executar_tarefa, tarefa, edicao)
        recarregar_a_lista()
        edicao_na_tela.refresh()

    def recarregar_a_lista() -> None:
        canais[:] = listar_canais(composicao.repositorio_lista())
        # a leitura guardada não muda com a lista: a tela só avisa que ela ficou para trás
        apoio.set_text(apoio_do_nicho(canais))
        lista_na_tela.refresh()
        conteudo.refresh()
        ajustar_botoes()

    async def adicionar() -> None:
        ids = separar_ids(campo_ids.value or "")
        campo_ids.value = ""
        await mudar_a_lista(tarefa_adicionar_canais(ids))

    def pedir_remocao() -> None:
        ids = _ids_selecionados()
        texto_da_remocao.set_text(
            f"Tirar {_plural(len(ids), 'canal', 'canais')} da lista? Dá para adicionar de novo depois "
            "(1 unidade de cota por canal)."
        )
        remocao.open()

    async def remover() -> None:
        remocao.close()
        await mudar_a_lista(tarefa_remover_canais(_ids_selecionados()))

    def _ids_selecionados() -> list[str]:
        tabela = refs.get("tabela")
        return [linha["id"] for linha in tabela.selected] if tabela else []

    async def gerar_relatorio() -> None:
        await run.io_bound(executar_tarefa, tarefa_gerar_relatorio(canais, dados), saida)
        saida_na_tela.refresh()

    with ui.dialog() as confirmacao, ui.card():
        texto_da_leitura = ui.label().classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, ler os canais", on_click=ver_outliers)

    with ui.dialog() as remocao, ui.card():
        texto_da_remocao = ui.label().classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=remocao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, tirar da lista", on_click=remover)

    def pedir_leitura() -> None:
        texto_da_leitura.set_text(texto_da_confirmacao(len(canais)))
        confirmacao.open()

    apoio, acoes = desenhar_cabecalho("Nicho", apoio_do_nicho(canais))
    with ui.expansion("Gerenciar a lista de canais", icon="list", value=not canais).classes(estilo.LARGURA_TOTAL):

        @ui.refreshable
        def lista_na_tela() -> None:
            refs["tabela"] = None
            if canais:
                refs["tabela"] = ui.table(
                    columns=COLUNAS_DA_LISTA,
                    rows=[{"nome": c.nome, "id": c.id} for c in canais],
                    row_key="id",
                    selection="multiple",
                    on_select=lambda _: ajustar_botoes(),
                ).classes(estilo.TABELA)

        lista_na_tela()
        campo_ids = ui.input("ID de um ou mais canais (UC...), separados por espaço ou vírgula").classes(
            estilo.CAMPO_LARGO
        )
        campo_ids.mark("ids-novos")
        ui.label(TEXTO_DO_CUSTO_DE_ADICIONAR).classes(estilo.DISCRETO)
        with ui.row().classes(estilo.LINHA_CENTRALIZADA):
            botao_adicionar = ui.button("Adicionar canais", icon="add", on_click=adicionar)
            botao_remover = ui.button("Remover selecionados", icon="delete", on_click=pedir_remocao).props(
                estilo.PROP_BOTAO_SECUNDARIO
            )

    @ui.refreshable
    def edicao_na_tela() -> None:
        if edicao.erro:
            ui.label(edicao.erro).classes(estilo.ERRO)
        for linha in edicao.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    edicao_na_tela()

    with acoes:
        botao_ver = ui.button("Ver outliers", icon="insights", on_click=pedir_leitura)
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
        ocupado = leitura.rodando or saida.rodando or edicao.rodando
        botao_ver.set_enabled(bool(canais) and not ocupado)
        botao_adicionar.set_enabled(not ocupado)
        botao_remover.set_enabled(bool(_ids_selecionados()) and not ocupado)
        botao_relatorio.set_enabled(dados["outliers"] is not None and not ocupado)
        botao_pasta.set_visibility(saida.pasta is not None)
        carregando.set_visibility(ocupado)
        if leitura.rodando:
            situacao_na_tela.refresh()

    @ui.refreshable
    def conteudo() -> None:
        canais_lidos = dados["canais_lidos"]
        tela = montar_tela_nicho(
            canais,
            dados["outliers"],
            dados["filtro"],
            dados["lidos_em"],
            None if canais_lidos is None else [c.id for c in canais_lidos],
        )
        if tela.nota_da_lista:
            desenhar_nota(tela.nota_da_lista, alerta=True)
        with ui.element("div").classes(estilo.GRADE_DE_CARTOES):
            for cartao in tela.cartoes:
                with ui.element("div").classes(estilo.CARTAO):
                    ui.label(cartao.rotulo).classes(estilo.CARTAO_ROTULO)
                    ui.label(cartao.valor).classes(estilo.CARTAO_VALOR)
                    ui.label(cartao.apoio).classes(estilo.CARTAO_APOIO)
        if tela.mensagem_vazia:
            ui.label(tela.mensagem_vazia).classes(estilo.TEXTO_COM_MARGEM)
        if dados["outliers"] is not None and (tela.linhas or dados["filtro"] is not FiltroDeTipo.TODOS):
            ui.toggle(
                [f.value for f in FiltroDeTipo], value=dados["filtro"].value, on_change=mudar_filtro
            ).classes(estilo.FILTRO)
        if tela.linhas:
            tabela = ui.table(columns=COLUNAS, rows=[vars(l) for l in tela.linhas], row_key="video_id")
            tabela.classes(estilo.TABELA)
            tabela.add_slot("body-cell-razao", estilo.PROP_CELULA_DA_RAZAO)
            tabela.add_slot("body-cell-tipo", estilo.PROP_CELULA_DO_TIPO)

    def mudar_filtro(evento) -> None:
        dados["filtro"] = FiltroDeTipo(evento.value)
        conteudo.refresh()

    situacao_na_tela()
    saida_na_tela()
    conteudo()
    ui.timer(0.5, ajustar_botoes)
    ajustar_botoes()
    return recarregar_a_lista
