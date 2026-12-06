"""O painel de detalhe de um vídeo: só desenha o texto pronto de `detalhe_do_video`."""

from nicegui import ui

from sonda.apresentacao import estilo
from sonda.apresentacao.detalhe_do_video import DetalheDoVideo

COLUNAS_DA_RETENCAO = 4
COLUNAS_DAS_FONTES = 5


def desenhar_detalhe(detalhe: DetalheDoVideo) -> None:
    """Desenha o detalhe no contêiner atual."""
    ui.label(detalhe.titulo).classes(estilo.PAINEL_TITULO)
    ui.label(detalhe.subtitulo).classes(estilo.DISCRETO)
    if detalhe.aviso_do_tipo:
        ui.label(detalhe.aviso_do_tipo).classes(estilo.NOTA_DE_ALERTA)
    with ui.element("div").classes(estilo.GRADE_DE_NUMEROS):
        for nome, valor in detalhe.numeros:
            with ui.column():
                ui.label(nome).classes(estilo.NUMERO_ROTULO)
                ui.label(valor).classes(estilo.NUMERO_VALOR)
    _retencao(detalhe)
    _fontes(detalhe)


def _retencao(detalhe: DetalheDoVideo) -> None:
    ui.label("Retenção").classes(estilo.TITULO_DE_SECAO)
    if detalhe.aviso_da_retencao:
        ui.label(detalhe.aviso_da_retencao).classes(estilo.AVISO)
        return
    with ui.grid(columns=COLUNAS_DA_RETENCAO).classes(estilo.LARGURA_TOTAL):
        for cabecalho in ("Momento", "", "Ainda assistindo", "vs. parecidos"):
            ui.label(cabecalho).classes(estilo.DISCRETO)
        for linha in detalhe.retencao:
            ui.label(linha.momento).classes(estilo.TEXTO)
            ui.linear_progress(value=linha.fracao, show_value=False).props(estilo.PROP_BARRA)
            ui.label(linha.audiencia).classes(estilo.TEXTO)
            ui.label(linha.relativo).classes(estilo.TEXTO)
    if detalhe.maior_queda:
        ui.label(detalhe.maior_queda).classes(estilo.DESTAQUE_DA_QUEDA)


def _fontes(detalhe: DetalheDoVideo) -> None:
    ui.label("Fontes de tráfego").classes(estilo.TITULO_DE_SECAO)
    if detalhe.aviso_das_fontes:
        ui.label(detalhe.aviso_das_fontes).classes(estilo.AVISO)
        return
    with ui.grid(columns=COLUNAS_DAS_FONTES).classes(estilo.LARGURA_TOTAL):
        for cabecalho in ("Fonte", "", "Views", "% das views", "Minutos"):
            ui.label(cabecalho).classes(estilo.DISCRETO)
        for linha in detalhe.fontes:
            ui.label(linha.fonte).classes(estilo.TEXTO)
            ui.linear_progress(value=linha.fracao, show_value=False).props(estilo.PROP_BARRA)
            ui.label(linha.views).classes(estilo.TEXTO)
            ui.label(linha.parte).classes(estilo.TEXTO)
            ui.label(linha.minutos).classes(estilo.TEXTO)
