"""Aplica à página o tema e a cor de destaque escolhidos: CSS, cores do Quasar e modo escuro.

Os valores vêm de `temas.py`; o CSS dos componentes, de `assets/sonda.css`. A troca vale na hora,
sem reiniciar (a página é refeita), e a escolha fica guardada na tabela de ajustes.
"""

from pathlib import Path

from nicegui import ui

from sonda import composicao
from sonda.aplicacao.gerenciar_ajustes import cor_de_destaque, tema_escolhido
from sonda.apresentacao.temas import TEMA_PADRAO, css_do_tema, ids_dos_temas, tema_escuro, variaveis_do_tema

PASTA_DE_ASSETS = Path(__file__).parent / "assets"
CAMINHO_DOS_ASSETS = "/sonda-assets"  # onde `abrir()` serve a pasta de assets


def aparencia_do_usuario() -> tuple[str, str | None]:
    """(tema, cor de destaque) guardados; sem escolha, o tema neutro escuro e a cor do tema."""
    ajustes = composicao.repositorio_ajustes()
    return tema_escolhido(ajustes, ids_dos_temas(), TEMA_PADRAO), cor_de_destaque(ajustes)


def aplicar_aparencia() -> None:
    """Chamada no começo de cada página, antes de desenhar as telas."""
    tema, destaque = aparencia_do_usuario()
    variaveis = variaveis_do_tema(tema, destaque)
    ui.add_css((PASTA_DE_ASSETS / "sonda.css").read_text(encoding="utf-8"))
    ui.add_css(css_do_tema(tema, destaque))
    ui.colors(
        primary=variaveis["--destaque"],
        secondary=variaveis["--destaque2"],
        positive=variaveis["--ok"],
        warning=variaveis["--aviso"],
        negative=variaveis["--erro"],
    )
    ui.dark_mode(tema_escuro(tema))
