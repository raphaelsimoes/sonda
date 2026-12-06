"""Janela do app (Fase 2): NiceGUI em modo nativo. Só liga a tela aos casos de uso da Fase 1."""

import os
from collections.abc import Callable
from pathlib import Path

from nicegui import app as servidor
from nicegui import run, ui

from sonda import composicao
from sonda.aplicacao.atualizar_canal import atualizar_canal
from sonda.aplicacao.completar_canal import completar_canal
from sonda.aplicacao.gerar_relatorio_canal import gerar_relatorio_canal
from sonda.aplicacao.montar_relatorio_canal import montar_relatorio_canal
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.apresentacao.configuracao_na_tela import abrir_na_configuracao
from sonda.apresentacao import estilo
from sonda.apresentacao.aparencia import PASTA_DE_ASSETS, CAMINHO_DOS_ASSETS, aplicar_aparencia
from sonda.apresentacao.cabecalho_da_tela import desenhar_cabecalho
from sonda.apresentacao.detalhe_do_video import montar_detalhe
from sonda.apresentacao.identidade_do_processo import instalar_id_na_janela
from sonda.apresentacao.nota_na_tela import desenhar_nota
from sonda.apresentacao.menu_na_tela import (
    GRUPOS_DO_MENU,
    ITENS_DE_BAIXO,
    URL_DO_LOGO,
    ItemDoMenu,
    chave_inicial,
    contador_de_pendentes,
    marcador_do_menu,
    opcoes_da_janela,
    texto_do_contador,
)
from sonda.apresentacao.painel_ajuda_da_ia import painel_ajuda_da_ia
from sonda.apresentacao.painel_ajustes import painel_ajustes
from sonda.apresentacao.painel_faixa_do_login import painel_faixa_do_login
from sonda.apresentacao.painel_candidatos import painel_candidatos
from sonda.apresentacao.painel_configuracao import painel_configuracao
from sonda.apresentacao.painel_descobrir import painel_descobrir
from sonda.apresentacao.painel_detalhe import desenhar_detalhe
from sonda.apresentacao.painel_nicho import estado_do_nicho, painel_nicho
from sonda.apresentacao.painel_palavras import painel_palavras
from sonda.apresentacao.painel_configuracao import tarefa_entrar as _tarefa_entrar_de_novo
from sonda.apresentacao.tarefa_na_tela import (
    TEXTO_DA_CONFIRMACAO,
    Desfecho,
    Progresso,
    SituacaoDaTarefa,
    desfecho_da_atualizacao,
    desfecho_do_relatorio,
    desfecho_do_tentar_de_novo,
    executar_tarefa,
)
from sonda.apresentacao.tela_meu_canal import titulos_dos_videos, FiltroDeTipo, montar_tela
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_canal import RelatorioCanal

DIAS_DO_PERIODO = 28
LINHAS_DE_ANDAMENTO = 6
COLUNAS = [
    {"name": "titulo", "label": "Vídeo", "field": "titulo", "align": "left"},
    {"name": "tipo", "label": "Tipo", "field": "tipo", "align": "left"},
    {"name": "impressoes", "label": "Impressões", "field": "impressoes", "align": "right"},
    {"name": "ctr", "label": "CTR", "field": "ctr", "align": "right"},
    {"name": "views", "label": "Views", "field": "views", "align": "right"},
    {"name": "retencao", "label": "Retenção", "field": "retencao", "align": "right"},
]
AVISO_SEM_DADOS = "Ainda não há dados do canal guardados. Clique em Atualizar para baixar."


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


def _tarefa_atualizar(progresso: Progresso) -> Desfecho:
    resultado = atualizar_canal(
        composicao.relatorios_em_lote(),
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        DIAS_DO_PERIODO,
        progresso,
    )
    return desfecho_da_atualizacao(resultado)


def _tarefa_tentar_de_novo(progresso: Progresso) -> Desfecho:
    resultado = completar_canal(
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        DIAS_DO_PERIODO,
        progresso,
    )
    return desfecho_do_tentar_de_novo(resultado)


def _tarefa_gerar_relatorio(progresso: Progresso) -> Desfecho:
    resultado = gerar_relatorio_canal(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        composicao.gravador_do_relatorio_do_canal(),
        DIAS_DO_PERIODO,
        composicao.agora().astimezone(),
        composicao.limite_poucos_dados(),
    )
    return desfecho_do_relatorio(resultado)


def abrir_pasta(pasta: Path) -> None:
    """Abre a pasta no Explorador de Arquivos (o app só roda no Windows)."""
    os.startfile(pasta)


_RETOMAR: dict[str, str] = {}  # a tela a reabrir depois de trocar a aparência (a página é refeita)


def _recarregar_na_tela(tela: str) -> None:
    """A aparência vale na hora: refaz a página, voltando à mesma tela."""
    _RETOMAR["tela"] = tela
    ui.navigate.reload()


def _pagina() -> None:
    aplicar_aparencia()
    dados_do_canal: dict = {"relatorio": None, "erro": None, "filtro": FiltroDeTipo.TODOS}
    # Enquanto falta algo na configuração, o app abre direto nela.
    ativo = {
        "tela": _RETOMAR.pop("tela", None)
        or chave_inicial(abrir_na_configuracao(composicao.estado_da_configuracao()))
    }

    def ir_para(tela: str) -> None:
        ativo["tela"] = tela
        paineis.set_value(tela)
        menu.refresh()

    @ui.refreshable
    def menu() -> None:
        for grupo in GRUPOS_DO_MENU:
            ui.label(grupo.nome).classes(estilo.GRUPO_DO_MENU)
            for item in grupo.itens:
                _item_do_menu(item, ativo["tela"], ir_para)
        ui.element("div").classes(estilo.ESPACO_FLEXIVEL)
        for item in ITENS_DE_BAIXO:
            _item_do_menu(item, ativo["tela"], ir_para)

    with ui.left_drawer(value=True, fixed=True).props(estilo.PROP_MENU_LATERAL):
        with ui.row().classes(estilo.MARCA):
            ui.image(URL_DO_LOGO).classes(estilo.LOGO)
            ui.label("Sonda").classes(estilo.MARCA_NOME)
        menu()

    def candidatos_mudaram() -> None:
        recarregar_candidatos()
        menu.refresh()  # o contador de pendentes

    with ui.column().classes(estilo.CONTEUDO):
        painel_faixa_do_login(ao_entrar=lambda: recarregar_canal())
        with ui.tab_panels(None, value=ativo["tela"]).classes(estilo.LARGURA_TOTAL) as paineis:
            with ui.tab_panel("Meu canal"):
                recarregar_canal = _meu_canal(dados_do_canal)
            with ui.tab_panel("Nicho"):
                dados_do_nicho = estado_do_nicho()
                recarregar_nicho = painel_nicho(lambda pasta: abrir_pasta(pasta), dados_do_nicho)
            with ui.tab_panel("Candidatos"):
                recarregar_candidatos = painel_candidatos(
                    ao_mudar_a_lista=lambda: (recarregar_nicho(), menu.refresh())
                )
            with ui.tab_panel("Palavras-chave"):
                painel_palavras(
                    dados_do_nicho,
                    ao_ler_outliers=recarregar_nicho,
                    titulos_do_canal=lambda: titulos_dos_videos(dados_do_canal["relatorio"]),
                )
            with ui.tab_panel("Descobrir"):
                painel_descobrir(ao_achar_candidatos=candidatos_mudaram)
            with ui.tab_panel("Ajuda da IA"):
                painel_ajuda_da_ia(dados_do_canal, dados_do_nicho, abrir_pasta=lambda pasta: abrir_pasta(pasta))
            with ui.tab_panel("Configuração"):
                painel_configuracao()
            with ui.tab_panel("Ajustes"):
                painel_ajustes(
                    ao_mudar=recarregar_canal,
                    ao_trocar_aparencia=lambda: _recarregar_na_tela("Ajustes"),
                    abrir_pasta=lambda pasta: abrir_pasta(pasta),
                )


def _item_do_menu(item: ItemDoMenu, ativo: str, ir_para: Callable[[str], None]) -> None:
    classes = estilo.ITEM_DO_MENU_ATIVO if item.rotulo == ativo else estilo.ITEM_DO_MENU
    with ui.element("div").classes(classes).mark(marcador_do_menu(item.rotulo)).on("click", lambda: ir_para(item.rotulo)):
        ui.icon(item.icone).classes(estilo.ICONE_DO_MENU)
        ui.label(item.rotulo)
        if item.com_contador:
            texto = texto_do_contador(contador_de_pendentes(composicao.repositorio_candidatos()))
            ui.label(texto).classes(estilo.CONTADOR_DO_MENU).mark("contador-de-candidatos").set_visibility(bool(texto))


def _meu_canal(dados: dict) -> Callable[[], None]:
    """Desenha a aba e devolve a função que recarrega a tabela (usada quando um ajuste muda)."""
    situacao = SituacaoDaTarefa()
    saida = SituacaoDaTarefa()  # o relatório tem a própria situação: não apaga o resumo da atualização

    def recarregar() -> None:
        try:
            dados["relatorio"], dados["erro"] = carregar_relatorio(), None
        except Exception as erro:  # a tela nunca mostra traceback: só a mensagem em português
            texto = _texto_do_erro(erro)
            if texto is None:
                raise
            dados["relatorio"], dados["erro"] = None, texto

    async def rodar(tarefa) -> None:
        await run.io_bound(executar_tarefa, tarefa, situacao)
        await run.io_bound(recarregar)
        conteudo.refresh()
        situacao_na_tela()

    async def gerar_relatorio() -> None:
        await run.io_bound(executar_tarefa, _tarefa_gerar_relatorio, saida)
        saida_na_tela.refresh()

    async def confirmar_atualizacao() -> None:
        confirmacao.close()
        await rodar(_tarefa_atualizar)

    recarregar()

    with ui.dialog() as confirmacao, ui.card():
        ui.label(TEXTO_DA_CONFIRMACAO).classes(estilo.CAIXA_DE_TEXTO)
        with ui.row().classes(estilo.LINHA_A_DIREITA):
            ui.button("Cancelar", on_click=confirmacao.close).props(estilo.PROP_BOTAO_SECUNDARIO)
            ui.button("Sim, atualizar", on_click=confirmar_atualizacao)

    with ui.dialog().props(estilo.PROP_PAINEL_LATERAL) as dialogo_detalhe, ui.card().classes(estilo.PAINEL_LATERAL):

        @ui.refreshable
        def detalhe_na_tela() -> None:
            if dados.get("detalhe"):
                desenhar_detalhe(dados["detalhe"])

        detalhe_na_tela()
        ui.button("Fechar", on_click=dialogo_detalhe.close).props(estilo.PROP_BOTAO_SECUNDARIO)

    def abrir_detalhe(evento) -> None:
        """Clique numa linha da tabela: args = [clique, linha, posição]."""
        detalhe = montar_detalhe(dados["relatorio"], evento.args[1]["video_id"])
        if detalhe is None:
            return
        dados["detalhe"] = detalhe
        detalhe_na_tela.refresh()
        dialogo_detalhe.open()

    tela_inicial = None if dados["erro"] or dados["relatorio"] is None else montar_tela(dados["relatorio"], dados["filtro"])
    apoio, acoes = desenhar_cabecalho("Meu canal", tela_inicial.estado if tela_inicial else "")
    with acoes:
        botao_atualizar = ui.button("Atualizar", icon="refresh", on_click=confirmacao.open)
        botao_tentar = ui.button("Tentar de novo só o que falhou", on_click=lambda: rodar(_tarefa_tentar_de_novo))
        botao_login = ui.button("Entrar de novo", icon="login", on_click=lambda: rodar(_tarefa_entrar_de_novo))
        botao_login.props(estilo.PROP_BOTAO_DE_ALERTA)
        botao_relatorio = ui.button("Gerar relatório", icon="description", on_click=gerar_relatorio)
        botao_pasta = ui.button(
            "Abrir pasta dos relatórios", icon="folder_open", on_click=lambda: abrir_pasta(saida.pasta)
        ).props(estilo.PROP_BOTAO_SECUNDARIO)
        carregando = ui.spinner(size=estilo.TAMANHO_DO_SPINNER)

    @ui.refreshable
    def situacao_na_tela() -> None:
        if situacao.rodando:
            for linha in situacao.andamento[-LINHAS_DE_ANDAMENTO:]:
                ui.label(linha).classes(estilo.DISCRETO)
        if situacao.erro:
            ui.label(situacao.erro).classes(estilo.ERRO)
        for linha in situacao.resumo:
            ui.label(linha).classes(estilo.TEXTO)
        if situacao.falhas:
            ui.label(f"{len(situacao.falhas)} tipo(s) de falha; dá para tentar de novo só o que falhou:").classes(
                estilo.AVISO
            )
            for linha in situacao.falhas:
                ui.label(f"· {linha}").classes(estilo.AVISO_DISCRETO)

    @ui.refreshable
    def saida_na_tela() -> None:
        if saida.erro:
            ui.label(saida.erro).classes(estilo.ERRO)
        for linha in saida.resumo:
            ui.label(linha).classes(estilo.TEXTO)

    def ajustar_botoes() -> None:
        ocupado = situacao.rodando or saida.rodando
        for botao in (botao_atualizar, botao_tentar, botao_login, botao_relatorio):
            botao.set_enabled(not ocupado)
        botao_tentar.set_visibility(situacao.pode_tentar_de_novo)
        botao_login.set_visibility(situacao.precisa_de_login)
        botao_pasta.set_visibility(saida.pasta is not None)
        carregando.set_visibility(ocupado)
        if situacao.rodando:
            situacao_na_tela.refresh()

    situacao_na_tela()
    saida_na_tela()
    ui.timer(0.5, ajustar_botoes)
    ajustar_botoes()

    @ui.refreshable
    def conteudo() -> None:
        if dados["erro"]:
            apoio.set_text("")
            ui.label(dados["erro"]).classes(estilo.TEXTO_COM_MARGEM)
            return
        tela = montar_tela(dados["relatorio"], dados["filtro"])
        apoio.set_text(tela.estado)
        with ui.element("div").classes(estilo.GRADE_DE_CARTOES):
            for cartao in tela.cartoes:
                with ui.element("div").classes(estilo.CARTAO):
                    ui.label(cartao.rotulo).classes(estilo.CARTAO_ROTULO)
                    ui.label(cartao.valor).classes(estilo.CARTAO_VALOR)
                    ui.label(cartao.apoio).classes(estilo.CARTAO_APOIO)
        for aviso in tela.avisos:
            desenhar_nota(aviso, alerta=aviso in tela.alertas)
        if tela.mensagem_vazia:
            ui.label(tela.mensagem_vazia).classes(estilo.TEXTO_COM_MARGEM)
        else:
            tabela = ui.table(columns=COLUNAS, rows=[vars(l) for l in tela.linhas], row_key="video_id")
            tabela.classes(estilo.TABELA)
            tabela.add_slot("body-cell-tipo", estilo.PROP_CELULA_DO_TIPO)
            tabela.add_slot("body-cell-retencao", estilo.PROP_CELULA_DA_RETENCAO)
            tabela.on("rowClick", abrir_detalhe)
            ui.label("Clique numa linha para ver a retenção e as fontes de tráfego do vídeo.").classes(
                estilo.DISCRETO
            )

    def mudar_filtro(evento) -> None:
        dados["filtro"] = FiltroDeTipo(evento.value)
        conteudo.refresh()

    ui.toggle(
        [f.value for f in FiltroDeTipo], value=FiltroDeTipo.TODOS.value, on_change=mudar_filtro
    ).classes(estilo.FILTRO)
    conteudo()

    def recarregar_e_redesenhar() -> None:
        recarregar()
        conteudo.refresh()

    return recarregar_e_redesenhar


def abrir() -> int:
    servidor.add_static_files(CAMINHO_DOS_ASSETS, PASTA_DE_ASSETS)  # fontes e logo, sempre de dentro do projeto
    ui.page("/")(_pagina)
    janela, inicio = opcoes_da_janela()
    servidor.native.window_args.update(janela)  # tamanho mínimo
    servidor.native.start_args.update(inicio)  # ícone (o WinForms do pywebview o lê daqui)
    instalar_id_na_janela()  # ícone da Sonda (e não o do Python) na barra de tarefas
    ui.run(native=True, title="Sonda", window_size=estilo.TAMANHO_DA_JANELA, reload=False, show=False)
    return 0
