"""Os textos e a validação do cartão "Aparência" dos Ajustes: sem NiceGUI, testável sem janela."""

from sonda.aplicacao.gerenciar_ajustes import definir_cor_de_destaque, definir_tema, restaurar_aparencia
from sonda.aplicacao.portas import RepositorioAjustes
from sonda.apresentacao.ajustes_na_tela import ResultadoDoAjuste
from sonda.apresentacao.temas import TEMAS, ids_dos_temas
from sonda.dominio.erros import ErroSonda

OPCOES_DE_TEMA = {tema.id: tema.nome for tema in TEMAS}


def descrever_aparencia(tema: str, destaque: str | None) -> str:
    nome = OPCOES_DE_TEMA.get(tema, tema)
    if destaque is None:
        return f"Hoje: {nome}, com a cor de destaque do tema."
    return f"Hoje: {nome}, com a cor de destaque {destaque} (escolhida por você)."


def trocar_tema(tema: str, ajustes: RepositorioAjustes) -> ResultadoDoAjuste:
    try:
        definir_tema(ajustes, tema, ids_dos_temas())
    except ErroSonda as erro:
        return ResultadoDoAjuste(str(erro), erro=True)
    return ResultadoDoAjuste(f"Tema trocado: {OPCOES_DE_TEMA[tema]}.")


def trocar_cor(texto: str, ajustes: RepositorioAjustes) -> ResultadoDoAjuste:
    try:
        definir_cor_de_destaque(ajustes, texto.strip())
    except ErroSonda as erro:
        return ResultadoDoAjuste(str(erro), erro=True)
    return ResultadoDoAjuste(f"Cor de destaque trocada: {texto.strip().upper()}.")


def restaurar_a_aparencia(ajustes: RepositorioAjustes) -> ResultadoDoAjuste:
    restaurar_aparencia(ajustes)
    return ResultadoDoAjuste("Aparência restaurada: tema neutro escuro e a cor de destaque do tema.")
