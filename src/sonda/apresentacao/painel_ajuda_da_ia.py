"""A aba "Ajuda da IA": monta o pacote de dados para o usuário copiar e colar na IA que usa.

Nada aqui chama IA nem a API do YouTube: só usa o que já está carregado (Meu canal e Nicho) ou guardado
(palavras-chave). Os textos e a montagem vêm de `ajuda_da_ia_na_tela`.
"""

import webbrowser
from collections.abc import Callable
from pathlib import Path

from nicegui import ui

from sonda import composicao
from sonda.apresentacao import estilo
from sonda.apresentacao.ajuda_da_ia_na_tela import (
    NOTA_DA_AJUDA,
    OUTLIERS_MAXIMO,
    OUTLIERS_PADRAO,
    OUTRA_PERGUNTA,
    SITES_DE_IA,
    PERGUNTAS_PRONTAS,
    TEXTO_COPIA_FALHOU,
    TEXTO_COPIADO,
    ResultadoDoSalvamento,
    abrir_site_da_ia,
    DadosDaIA,
    PedidoDaIA,
    javascript_para_copiar,
    javascript_para_selecionar,
    montar_pacote,
    normalizar_quantos_outliers,
    opcoes_dos_blocos,
    salvar_da_tela,
    texto_da_contagem,
    texto_do_tamanho,
)
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import APOIO_DA_AJUDA_DA_IA
from sonda.apresentacao.nota_na_tela import desenhar_nota

PRAZO_DA_COPIA = 3.0  # segundos para o navegador da janela responder


TEXTO_DOS_ATALHOS = "Depois de copiar, abra a IA que você usa (só abre o site; o app não envia nada):"


def painel_ajuda_da_ia(dados_do_canal: dict, dados_do_nicho: dict, abrir_pasta: Callable[[Path], None]) -> None:
    """Desenha a aba. Lê os dados já carregados a cada mudança; nunca busca nada."""
    estado: dict = {"salvamento": None, "marcados": set(), "assinatura": None, "previa": None, "texto": "", "n": OUTLIERS_PADRAO}

    def ler_dados() -> DadosDaIA:
        return DadosDaIA(
            dados_do_canal.get("relatorio"), dados_do_nicho.get("outliers"), composicao.repositorio_palavras().carregar()
        )

    def quantos() -> int:
        return estado["n"]

    def pergunta() -> str:
        return (campo_outra.value or "") if escolha.value == OUTRA_PERGUNTA else escolha.value

    def reiniciar_marcas(dados: DadosDaIA) -> None:
        estado["marcados"] = {o.bloco for o in opcoes_dos_blocos(dados, quantos()) if o.disponivel}

    def alternar(bloco, marcado: bool) -> None:
        estado["marcados"].add(bloco) if marcado else estado["marcados"].discard(bloco)
        previa.refresh()

    def mudou_o_n(_=None) -> None:
        estado["n"] = normalizar_quantos_outliers(campo_n.value)
        blocos.refresh()
        previa.refresh()

    def mudou_a_pergunta(_=None) -> None:
        campo_outra.set_visibility(escolha.value == OUTRA_PERGUNTA)
        previa.refresh()

    async def copiar() -> None:
        copiou = await ui.run_javascript(javascript_para_copiar(estado["texto"]), timeout=PRAZO_DA_COPIA)
        if copiou:
            aviso.set_text(TEXTO_COPIADO)
            return
        if estado["previa"] is not None:  # plano B: deixa o texto selecionado para o Ctrl+C
            ui.run_javascript(javascript_para_selecionar(estado["previa"].id))
        aviso.set_text(TEXTO_COPIA_FALHOU)

    def salvar() -> None:
        estado["salvamento"] = salvar_da_tela(
            estado["texto"], composicao.agora().astimezone(), composicao.gravador_do_pacote_da_ia()
        )
        salvamento.refresh()

    def abrir_a_pasta(resultado: ResultadoDoSalvamento) -> None:
        if resultado.pasta is not None:
            abrir_pasta(resultado.pasta)

    def acompanhar_os_dados() -> None:
        """Os dados mudam em outras abas (Atualizar, Ver outliers, palavras): refaz as opções quando mudarem."""
        dados = ler_dados()
        outliers = dados.outliers
        assinatura = (
            id(dados.relatorio), None if outliers is None else len(outliers), tuple(dados.palavras),
        )
        if assinatura != estado["assinatura"]:
            estado["assinatura"] = assinatura
            reiniciar_marcas(dados)
            blocos.refresh()
            previa.refresh()

    apoio_ignorado, acoes = desenhar_cabecalho("Ajuda da IA", APOIO_DA_AJUDA_DA_IA)
    with acoes:
        ui.button("Copiar pacote", icon="content_copy", on_click=copiar).mark("copiar-pacote")
        ui.button("Salvar como .md", icon="save", on_click=salvar).props(estilo.PROP_BOTAO_SECUNDARIO).mark(
            "salvar-pacote"
        )
    desenhar_nota(NOTA_DA_AJUDA)

    with ui.element("div").classes(estilo.GRADE_DE_DUAS_COLUNAS):
        with ui.element("div").classes(estilo.COLUNA_DA_GRADE):
            with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
                ui.label("1. O que você quer decidir?").classes(estilo.TITULO_DO_CARTAO)
                escolha = ui.radio([*PERGUNTAS_PRONTAS, OUTRA_PERGUNTA], value=PERGUNTAS_PRONTAS[0], on_change=mudou_a_pergunta)
                escolha.mark("pergunta")
                campo_outra = ui.textarea("Escreva a sua pergunta", on_change=mudou_a_pergunta).classes(estilo.LARGURA_TOTAL)
                campo_outra.mark("outra-pergunta")
                campo_outra.set_visibility(False)
            with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
                ui.label("2. O que incluir no pacote?").classes(estilo.TITULO_DO_CARTAO)

                @ui.refreshable
                def blocos() -> None:
                    for opcao in opcoes_dos_blocos(ler_dados(), quantos()):
                        with ui.column().classes(estilo.OPCAO_DO_PACOTE):
                            caixa = ui.checkbox(
                                opcao.rotulo,
                                value=opcao.disponivel and opcao.bloco in estado["marcados"],
                                on_change=lambda evento, bloco=opcao.bloco: alternar(bloco, evento.value),
                            )
                            caixa.mark(f"bloco-{opcao.bloco.name.lower()}")
                            caixa.set_enabled(opcao.disponivel)
                            ui.label(texto_do_tamanho(opcao.tamanho) if opcao.disponivel else opcao.motivo).classes(
                                estilo.DISCRETO
                            )

                blocos()
                campo_n = ui.number(
                    "Outliers: primeiros N (do maior para o menor)", value=OUTLIERS_PADRAO, min=1, max=OUTLIERS_MAXIMO,
                    precision=0, on_change=mudou_o_n,
                ).classes(estilo.CAMPO_MEDIO)
                campo_n.mark("primeiros-n")
        with ui.element("div").classes(estilo.COLUNA_DA_GRADE):
            with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
                ui.label("3. Prévia do pacote").classes(estilo.TITULO_DO_CARTAO)

                @ui.refreshable
                def previa() -> None:
                    pacote = montar_pacote(ler_dados(), PedidoDaIA(pergunta(), frozenset(estado["marcados"]), quantos()))
                    contagem = texto_da_contagem(pacote)
                    ui.label(contagem.texto).classes(
                        estilo.CONTAGEM_EM_ALERTA if contagem.alerta else estilo.CONTAGEM_DA_PREVIA
                    ).mark("contagem-do-pacote")
                    estado["texto"] = pacote.texto
                    estado["previa"] = ui.label(pacote.texto).classes(estilo.PREVIA_DO_PACOTE).mark("previa-do-pacote")

                previa()
                aviso = ui.label().classes(estilo.TEXTO).mark("aviso-da-copia")

                @ui.refreshable
                def salvamento() -> None:
                    resultado = estado["salvamento"]
                    if resultado is None:
                        return
                    ui.label(resultado.mensagem).classes(estilo.ERRO if resultado.erro else estilo.TEXTO).mark(
                        "resultado-do-salvamento"
                    )
                    if resultado.pasta is not None:
                        ui.button(
                            "Abrir pasta dos relatórios", icon="folder_open",
                            on_click=lambda: abrir_a_pasta(resultado),
                        ).props(estilo.PROP_BOTAO_SECUNDARIO)

                salvamento()
                ui.label(TEXTO_DOS_ATALHOS).classes(estilo.DISCRETO)
                with ui.row().classes(estilo.LINHA_CENTRALIZADA):
                    for nome in SITES_DE_IA:
                        ui.button(
                            nome, icon="open_in_new",
                            on_click=lambda _, site=nome: abrir_site_da_ia(site, lambda url: webbrowser.open(url)),
                        ).props(estilo.PROP_BOTAO_SECUNDARIO).mark(f"site-{nome.lower()}")

    acompanhar_os_dados()
    ui.timer(0.5, acompanhar_os_dados)
