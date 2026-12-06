"""A aba "Ajustes" da janela: por ora, o limite de "poucos dados" do CTR.

Só liga campo e botões ao caso de uso; os textos e a validação vêm de `ajustes_na_tela`.
"""

from collections.abc import Callable

from nicegui import ui

from sonda import composicao
from sonda.aplicacao.gerenciar_ajustes import limite_poucos_dados
from sonda.apresentacao import estilo
from sonda.apresentacao.ajustes_na_tela import (
    EXPLICACAO_DO_LIMITE,
    ResultadoDoAjuste,
    descrever_limite,
    restaurar_padrao,
    salvar_limite,
)


def _texto_do_campo(valor: float | None) -> str:
    if valor is None:
        return ""
    return str(int(valor)) if float(valor).is_integer() else str(valor)


def painel_ajustes(ao_mudar: Callable[[], None]) -> None:
    """Desenha a aba; `ao_mudar` avisa o resto do app que um ajuste mudou (ex.: recarregar a tabela)."""
    resultado: dict[str, ResultadoDoAjuste | None] = {"ultimo": None}

    def atual() -> int:
        return limite_poucos_dados(composicao.repositorio_ajustes())

    def aplicar(novo: ResultadoDoAjuste) -> None:
        resultado["ultimo"] = novo
        if not novo.erro:
            campo.value = atual()
            ao_mudar()
        situacao.refresh()

    def salvar() -> None:
        aplicar(salvar_limite(_texto_do_campo(campo.value), composicao.repositorio_ajustes()))

    def voltar_ao_padrao() -> None:
        aplicar(restaurar_padrao(composicao.repositorio_ajustes()))

    ui.label("Poucos dados").classes(estilo.TITULO_DE_SECAO)
    ui.label(EXPLICACAO_DO_LIMITE).classes(estilo.TEXTO)

    @ui.refreshable
    def situacao() -> None:
        ui.label(descrever_limite(atual())).classes(estilo.SUBTITULO)
        ultimo = resultado["ultimo"]
        if ultimo is not None:
            ui.label(ultimo.mensagem).classes(estilo.ERRO if ultimo.erro else estilo.SUCESSO_COM_MARGEM)

    situacao()
    campo = ui.number("Limite de impressões", value=atual(), precision=0).classes(estilo.CAMPO_LARGO)
    with ui.row().classes(estilo.LINHA_CENTRALIZADA):
        ui.button("Salvar limite", icon="save", on_click=salvar)
        ui.button("Voltar ao padrão", on_click=voltar_ao_padrao).props(estilo.PROP_BOTAO_SECUNDARIO)
