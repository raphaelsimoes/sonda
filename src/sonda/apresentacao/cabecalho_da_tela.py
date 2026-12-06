"""Desenha o cabeçalho de uma tela: título grande, linha de apoio e, à direita, os botões de ação."""

from nicegui import ui

from sonda.apresentacao import estilo
from sonda.apresentacao.cabecalhos_na_tela import TITULOS_DAS_TELAS
from sonda.apresentacao.menu_na_tela import marcador_do_menu


def desenhar_cabecalho(tela: str, apoio: str) -> tuple[ui.label, ui.row]:
    """Devolve a linha de apoio (para `set_text` quando o estado mudar) e o contêiner dos botões de ação."""
    with ui.row().classes(estilo.CABECALHO):
        with ui.column().classes(estilo.CABECALHO_TEXTOS):
            ui.label(TITULOS_DAS_TELAS[tela]).classes(estilo.TITULO_DA_TELA).mark(f"titulo-{marcador_do_menu(tela)}")
            linha_de_apoio = ui.label(apoio).classes(estilo.APOIO_DA_TELA)
        acoes = ui.row().classes(estilo.ACOES_DO_CABECALHO)
    return linha_de_apoio, acoes
