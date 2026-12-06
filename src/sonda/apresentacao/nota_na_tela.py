"""Uma nota na tela: ícone e texto. Informativa (ícone "i" na cor de destaque) ou de alerta (triângulo na cor de aviso)."""

from nicegui import ui

from sonda.apresentacao import estilo


def desenhar_nota(texto: str, alerta: bool = False) -> None:
    with ui.row().classes(estilo.NOTA_DE_ALERTA if alerta else estilo.NOTA_INFORMATIVA):
        ui.icon("warning" if alerta else "info")
        ui.label(texto)
