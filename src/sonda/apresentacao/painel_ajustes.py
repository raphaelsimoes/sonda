"""A aba "Ajustes" da janela: aparência, backup do banco e o limite de "poucos dados" do CTR.

Só liga campo e botões ao caso de uso; os textos e a validação vêm de `ajustes_na_tela`.
"""

from collections.abc import Callable
from pathlib import Path

from nicegui import ui

from sonda import composicao
from sonda.aplicacao.gerenciar_ajustes import limite_poucos_dados
from sonda.apresentacao import estilo
from sonda.apresentacao.backup_na_tela import (
    EXPLICACAO_DO_BACKUP,
    ResultadoDoBackup,
    descrever_ultimo,
    fazer_backup_da_tela,
)
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.cabecalhos_na_tela import APOIO_DOS_AJUSTES
from sonda.apresentacao.aparencia import aparencia_do_usuario
from sonda.apresentacao.aparencia_na_tela import (
    OPCOES_DE_TEMA,
    descrever_aparencia,
    restaurar_a_aparencia,
    trocar_cor,
    trocar_tema,
)
from sonda.dominio.cores import cor_valida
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


def painel_ajustes(
    ao_mudar: Callable[[], None],
    ao_trocar_aparencia: Callable[[], None],
    abrir_pasta: Callable[[Path], None],
) -> None:
    """Desenha a aba; `ao_mudar` avisa o resto do app que um ajuste mudou (ex.: recarregar a tabela).

    `ao_trocar_aparencia` refaz a página para o tema ou a cor novos valerem na hora.
    `abrir_pasta` abre a pasta dos backups no Explorador de Arquivos.
    """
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

    def trocou(novo: ResultadoDoAjuste) -> None:
        if novo.erro:
            aviso_da_aparencia.set_text(novo.mensagem)
        else:
            ao_trocar_aparencia()

    def escolher_tema(evento) -> None:
        trocou(trocar_tema(evento.value, composicao.repositorio_ajustes()))

    def escolher_cor(evento) -> None:
        if cor_valida(evento.value):  # enquanto digita, só vale quando a cor está completa
            trocou(trocar_cor(evento.value, composicao.repositorio_ajustes()))

    def restaurar() -> None:
        trocou(restaurar_a_aparencia(composicao.repositorio_ajustes()))

    desenhar_cabecalho("Ajustes", APOIO_DOS_AJUSTES)
    tema_atual, destaque_atual = aparencia_do_usuario()

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("Aparência").classes(estilo.TITULO_DO_CARTAO)
        ui.label(descrever_aparencia(tema_atual, destaque_atual)).classes(estilo.SUBTITULO)
        with ui.row().classes(estilo.LINHA_DE_CAMPOS):
            ui.select(OPCOES_DE_TEMA, value=tema_atual, label="Tema", on_change=escolher_tema).classes(
                estilo.CAMPO_MEDIO
            ).mark("seletor-de-tema")
            ui.color_input("Cor de destaque", value=destaque_atual or "", on_change=escolher_cor).classes(
                estilo.CAMPO_MEDIO
            ).mark("cor-de-destaque")
            ui.button("Restaurar padrão", icon="restart_alt", on_click=restaurar).props(
                estilo.PROP_BOTAO_SECUNDARIO
            )
        aviso_da_aparencia = ui.label().classes(estilo.ERRO)

    backup: dict[str, ResultadoDoBackup | None] = {"ultimo_resultado": None}

    def fazer_o_backup() -> None:
        backup["ultimo_resultado"] = fazer_backup_da_tela(composicao.copiador_do_banco(), composicao.agora())
        situacao_do_backup.refresh()

    def abrir_a_pasta_dos_backups() -> None:
        resultado = backup["ultimo_resultado"]
        if resultado is not None and resultado.pasta is not None:
            abrir_pasta(resultado.pasta)

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("Backup").classes(estilo.TITULO_DO_CARTAO)
        ui.label(EXPLICACAO_DO_BACKUP).classes(estilo.TEXTO)

        @ui.refreshable
        def situacao_do_backup() -> None:
            resultado = backup["ultimo_resultado"]
            ultimo = composicao.copiador_do_banco().ultimo() if resultado is None else resultado.ultimo
            ui.label(descrever_ultimo(ultimo)).classes(estilo.SUBTITULO)
            if resultado is not None:
                ui.label(resultado.mensagem).classes(estilo.ERRO if resultado.erro else estilo.SUCESSO_COM_MARGEM)
                if resultado.pasta is not None:
                    ui.button("Abrir pasta dos backups", icon="folder_open", on_click=abrir_a_pasta_dos_backups).props(
                        estilo.PROP_BOTAO_SECUNDARIO
                    )

        situacao_do_backup()
        ui.button("Fazer backup agora", icon="backup", on_click=fazer_o_backup)

    with ui.element("div").classes(estilo.CARTAO_DE_SECAO):
        ui.label("Poucos dados").classes(estilo.TITULO_DO_CARTAO)
        ui.label(EXPLICACAO_DO_LIMITE).classes(estilo.TEXTO)

        @ui.refreshable
        def situacao() -> None:
            ui.label(descrever_limite(atual())).classes(estilo.SUBTITULO)
            ultimo = resultado["ultimo"]
            if ultimo is not None:
                ui.label(ultimo.mensagem).classes(estilo.ERRO if ultimo.erro else estilo.SUCESSO_COM_MARGEM)

        situacao()
        campo = ui.number("Limite de impressões", value=atual(), precision=0).classes(estilo.CAMPO_MEDIO)
        with ui.row().classes(estilo.LINHA_CENTRALIZADA):
            ui.button("Salvar limite", icon="save", on_click=salvar)
            ui.button("Voltar ao padrão", on_click=voltar_ao_padrao).props(estilo.PROP_BOTAO_SECUNDARIO)
