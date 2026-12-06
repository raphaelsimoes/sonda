"""A aba "Palavras-chave": as palavras da descoberta, cadastro, remoção e sugestões.

Só liga botões aos casos de uso; os textos vêm de `palavras_na_tela`. Cadastrar e remover não
gastam cota. Sugerir usa os outliers já lidos na aba Nicho; se ainda não houver, confirma o custo
da leitura antes e guarda o resultado para as duas abas.
"""

from collections.abc import Callable

from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.gerenciar_lista import listar_canais
from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import apoio_das_palavras
from sonda.apresentacao.painel_nicho import tarefa_ver_outliers
from sonda.apresentacao.palavras_na_tela import (
    TEXTO_DAS_SUGESTOES,
    TEXTO_DO_TEMA,
    TEXTO_SEM_SINAL,
    adicionar_da_tela,
    cadastrar_sugestoes_da_tela,
    linhas_de_palavras,
    linhas_de_sugestoes,
    remover_da_tela,
    sugestoes_do_tema_do_canal,
    sugestoes_dos_outliers,
)
from sonda.apresentacao.tarefa_na_tela import Desfecho, Progresso, SituacaoDaTarefa, Tarefa, executar_tarefa
from sonda.apresentacao.tela_nicho import texto_da_confirmacao
from sonda.dominio.palavras import Idioma

COLUNAS = [
    {"name": "idioma", "label": "Idioma", "field": "idioma", "align": "left"},
    {"name": "termo", "label": "Palavra-chave", "field": "termo", "align": "left"},
]
COLUNAS_DAS_SUGESTOES = [
    {"name": "numero", "label": "Nº", "field": "numero", "align": "right"},
    {"name": "termo", "label": "Sugestão", "field": "termo", "align": "left"},
    {"name": "idioma", "label": "Idioma", "field": "idioma", "align": "left"},
    {"name": "titulos", "label": "Aparece em", "field": "titulos", "align": "left"},
]
SEM_CANAIS = "A lista de acompanhamento está vazia: adicione canais na aba Nicho para poder sugerir palavras."


def painel_palavras(
    dados_do_nicho: dict, ao_ler_outliers: Callable[[], None], titulos_do_canal: Callable[[], list[str]]
) -> None:
    """Desenha a aba.

    `dados_do_nicho` é o estado de outliers compartilhado com a aba Nicho; `titulos_do_canal` entrega os
    títulos dos vídeos já carregados na aba Meu canal (sem nova chamada à API).
    """
    edicao, leitura = SituacaoDaTarefa(), SituacaoDaTarefa()
    refs: dict = {"tabela": None, "tabela_sugestoes": None, "sugestoes": [], "idioma": Idioma.PT.value}

    def _cadastradas() -> set[str]:
        return {p.termo for p in composicao.repositorio_palavras().carregar()}

    def chaves_marcadas() -> list[str]:
        tabela = refs["tabela"]
        return [linha["chave"] for linha in tabela.selected] if tabela else []

    def numeros_marcados() -> list[int]:
        tabela = refs["tabela_sugestoes"]
        return [linha["numero"] for linha in tabela.selected] if tabela else []

    def adicionar() -> None:
        resultado = adicionar_da_tela(campo_termo.value or "", Idioma(refs["idioma"]), composicao.repositorio_palavras())
        edicao.erro = resultado.mensagem if resultado.erro else None
        edicao.resumo = [] if resultado.erro else [resultado.mensagem]
        if not resultado.erro:
            campo_termo.value = ""
        lista.refresh()
        mensagem.refresh()

    def remover() -> None:
        edicao.erro, edicao.resumo = None, remover_da_tela(chaves_marcadas(), composicao.repositorio_palavras())
        lista.refresh()
        mensagem.refresh()
        ajustar_botoes()

    def mostrar_sugestoes() -> None:
        outliers = dados_do_nicho["outliers"] or []
        refs["sugestoes"] = sugestoes_dos_outliers(outliers, composicao.repositorio_palavras())
        sugestoes_na_tela.refresh()
        ajustar_botoes()

    def pedir_sugestoes() -> None:
        canais = listar_canais(composicao.repositorio_lista())
        if not canais:
            leitura.erro, leitura.resumo = SEM_CANAIS, []
            leitura_na_tela.refresh()
            return
        if dados_do_nicho["outliers"] is not None:
            leitura.erro, leitura.resumo = None, []
            leitura_na_tela.refresh()
            mostrar_sugestoes()
            return
        texto_da_leitura.set_text(texto_da_confirmacao(len(canais)))
        confirmacao.open()

    async def ler_e_sugerir() -> None:
        confirmacao.close()
        canais = listar_canais(composicao.repositorio_lista())
        await run.io_bound(executar_tarefa, tarefa_ver_outliers(canais, dados_do_nicho), leitura)
        leitura_na_tela.refresh()
        if dados_do_nicho["outliers"] is not None and not leitura.erro:
            ao_ler_outliers()
            mostrar_sugestoes()
        ajustar_botoes()

    def sugerir_do_tema() -> None:
        leitura.erro, leitura.resumo = None, []
        refs["sugestoes"] = sugestoes_do_tema_do_canal(
            titulos_do_canal(), campo_tema.value or "", composicao.repositorio_palavras()
        )
        if not refs["sugestoes"]:
            leitura.erro = TEXTO_SEM_SINAL
        leitura_na_tela.refresh()
        sugestoes_na_tela.refresh()
        ajustar_botoes()

    def cadastrar_marcadas() -> None:
        edicao.erro = None
        edicao.resumo = cadastrar_sugestoes_da_tela(
            refs["sugestoes"], numeros_marcados(), composicao.repositorio_palavras()
        )
        refs["sugestoes"] = [s for s in refs["sugestoes"] if s.termo not in _cadastradas()]
        lista.refresh()
        sugestoes_na_tela.refresh()
        mensagem.refresh()
        ajustar_botoes()

    with ui.dialog() as confirmacao, ui.card():
        texto_da_leitura = ui.label().classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, ler os canais para sugerir", on_click=ler_e_sugerir)

    apoio, _ = desenhar_cabecalho("Palavras-chave", "")

    @ui.refreshable
    def lista() -> None:
        apoio.set_text(apoio_das_palavras(composicao.repositorio_palavras()))
        linhas = linhas_de_palavras(composicao.repositorio_palavras())
        refs["tabela"] = None
        if linhas:
            refs["tabela"] = ui.table(
                columns=COLUNAS,
                rows=[vars(linha) for linha in linhas],
                row_key="chave",
                selection="multiple",
                on_select=lambda _: ajustar_botoes(),
            ).classes(estilo.TABELA)

    lista()
    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("Adicionar palavra").classes(estilo.TITULO_DO_CARTAO)
        campo_termo = ui.input("Nova palavra ou expressão").classes(estilo.CAMPO_LARGO)
        campo_termo.mark("termo-novo")
        ui.toggle([i.value for i in Idioma], value=refs["idioma"], on_change=lambda e: refs.update(idioma=e.value))
        with ui.row().classes(estilo.LINHA_CENTRALIZADA):
            ui.button("Adicionar palavra", icon="add", on_click=adicionar)
            botao_remover = ui.button("Remover palavras selecionadas", icon="delete", on_click=remover).props(
                estilo.PROP_BOTAO_SECUNDARIO
            )

    ui.label("Sugestões").classes(estilo.TITULO_DE_SECAO)
    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label(TEXTO_DAS_SUGESTOES).classes(estilo.DISCRETO)
        botao_sugerir = ui.button("Sugerir palavras", icon="lightbulb", on_click=pedir_sugestoes)
        ui.label(TEXTO_DO_TEMA).classes(estilo.DISCRETO)
        campo_tema = ui.textarea("Sobre o que é o seu canal? (1 a 3 frases)").classes(estilo.CAMPO_LARGO)
        campo_tema.mark("sobre-o-canal")
        botao_tema = ui.button("Sugerir termos do meu canal", icon="auto_awesome", on_click=sugerir_do_tema)

        @ui.refreshable
        def leitura_na_tela() -> None:
            if leitura.rodando:
                for linha in leitura.andamento[-4:]:
                    ui.label(linha).classes(estilo.DISCRETO)
            if leitura.erro:
                ui.label(leitura.erro).classes(estilo.ERRO)

        @ui.refreshable
        def sugestoes_na_tela() -> None:
            refs["tabela_sugestoes"] = None
            linhas = linhas_de_sugestoes(refs["sugestoes"])
            if not linhas:
                if dados_do_nicho["outliers"] is not None:
                    ui.label("Nenhuma sugestão nova nos títulos dos outliers lidos.").classes(estilo.TEXTO)
                return
            refs["tabela_sugestoes"] = ui.table(
                columns=COLUNAS_DAS_SUGESTOES,
                rows=[vars(linha) for linha in linhas],
                row_key="numero",
                selection="multiple",
                on_select=lambda _: ajustar_botoes(),
            ).classes(estilo.TABELA)

        leitura_na_tela()
        sugestoes_na_tela()
        botao_cadastrar = ui.button("Cadastrar sugestões marcadas", icon="playlist_add", on_click=cadastrar_marcadas)

    @ui.refreshable
    def mensagem() -> None:
        if edicao.erro:
            ui.label(edicao.erro).classes(estilo.ERRO)
        for linha in edicao.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    mensagem()

    def ajustar_botoes() -> None:
        livre = not leitura.rodando
        botao_remover.set_enabled(bool(chaves_marcadas()))
        botao_sugerir.set_enabled(livre)
        botao_tema.set_enabled(livre)
        botao_cadastrar.set_enabled(bool(numeros_marcados()) and livre)
        if leitura.rodando:
            leitura_na_tela.refresh()

    ajustar_botoes()
    ui.timer(0.5, ajustar_botoes)
