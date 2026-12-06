"""Janela do app (Fase 2): NiceGUI em modo nativo. Só liga a tela aos casos de uso da Fase 1."""

from nicegui import ui

from sonda import composicao
from sonda.aplicacao.montar_relatorio_canal import montar_relatorio_canal
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.apresentacao.tela_meu_canal import FiltroDeTipo, TelaMeuCanal, montar_tela
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_canal import RelatorioCanal

DIAS_DO_PERIODO = 28
COLUNAS = [
    {"name": "titulo", "label": "Vídeo", "field": "titulo", "align": "left"},
    {"name": "tipo", "label": "Tipo", "field": "tipo", "align": "left"},
    {"name": "impressoes", "label": "Impressões", "field": "impressoes", "align": "right"},
    {"name": "ctr", "label": "CTR", "field": "ctr", "align": "right"},
    {"name": "views", "label": "Views", "field": "views", "align": "right"},
    {"name": "retencao", "label": "Retenção", "field": "retencao", "align": "right"},
]
AVISO_SEM_DADOS = (
    "Ainda não há dados do canal guardados. O botão Atualizar chega na próxima etapa; "
    "por enquanto, rode no terminal: poetry run python -m sonda canal atualizar"
)


def carregar_relatorio() -> RelatorioCanal:
    """Lê só o que já está guardado (1 unidade da Data API para os títulos)."""
    return montar_relatorio_canal(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        DIAS_DO_PERIODO,
        composicao.agora().astimezone(),
        composicao.limite_poucos_dados(),
    )


def _texto_do_erro(erro: Exception) -> str | None:
    if isinstance(erro, SemAlcanceGuardado):
        return AVISO_SEM_DADOS
    if isinstance(erro, ErroSonda):
        return str(erro)
    return composicao.explicar_erro_de_rede(erro)


def _desenhar(relatorio: RelatorioCanal, filtro: FiltroDeTipo) -> TelaMeuCanal:
    tela = montar_tela(relatorio, filtro)
    ui.label(tela.estado).classes("text-subtitle1")
    for aviso in tela.avisos:
        ui.label(aviso).classes("text-caption text-grey-7")
    if tela.mensagem_vazia:
        ui.label(tela.mensagem_vazia).classes("text-body1 q-mt-md")
    else:
        ui.table(columns=COLUNAS, rows=[vars(l) for l in tela.linhas], row_key="titulo").classes("w-full")
    return tela


def _pagina() -> None:
    ui.label("Sonda · Meu canal").classes("text-h5")
    try:
        relatorio = carregar_relatorio()
    except Exception as erro:  # a tela nunca mostra traceback: só a mensagem em português
        texto = _texto_do_erro(erro)
        if texto is None:
            raise
        ui.label(texto).classes("text-body1 text-negative q-mt-md")
        return

    @ui.refreshable
    def conteudo(filtro: FiltroDeTipo) -> None:
        _desenhar(relatorio, filtro)

    ui.toggle(
        [f.value for f in FiltroDeTipo], value=FiltroDeTipo.TODOS.value,
        on_change=lambda e: conteudo.refresh(FiltroDeTipo(e.value)),
    )
    conteudo(FiltroDeTipo.TODOS)


def abrir() -> int:
    ui.page("/")(_pagina)
    ui.run(native=True, title="Sonda", window_size=(1100, 720), reload=False, show=False)
    return 0
