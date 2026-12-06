"""Linha de comando da Sonda (fase 1)."""

import argparse
import re
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from sonda import composicao
from sonda.aplicacao.ativar_relatorio_alcance import ativar_relatorio_de_alcance
from sonda.aplicacao.atualizar_canal import (
    LIMITE_DE_VIDEOS,
    Falha,
    ResultadoAtualizacao,
    atualizar_canal,
)
from sonda.aplicacao.completar_canal import completar_canal
from sonda.aplicacao.baixar_alcance import baixar_alcance
from sonda.aplicacao.baixar_desempenho import baixar_desempenho
from sonda.aplicacao.baixar_retencao import baixar_retencao
from sonda.aplicacao.baixar_trafego import baixar_trafego
from sonda.aplicacao.gerar_relatorio_canal import gerar_relatorio_canal
from sonda.aplicacao.ver_trafego import ver_trafego
from sonda.dominio.fontes_de_trafego import rotulo_da_fonte
from sonda.aplicacao.ver_retencao import ver_retencao
from sonda.dominio.formatacao import duracao_mmss, milhares, percentual, porcentagem, tamanho_de_arquivo
from sonda.dominio.retencao import (
    CurvaDeRetencao,
    audiencia_em,
    maior_queda,
    momento_do_video,
    momentos_da_curva,
)
from sonda.aplicacao.ver_alcance import PainelAlcance, ver_alcance
from sonda.aplicacao.ver_funil import PainelFunil, ver_funil
from sonda.aplicacao.gerenciar_ajustes import (
    definir_limite_poucos_dados,
    restaurar_limite_poucos_dados,
)
from sonda.dominio.desempenho import rotulo_do_tipo
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS, ResumoAlcance
from sonda.aplicacao.consultar_relatorios_alcance import consultar_relatorios_de_alcance
from sonda.aplicacao.controlar_cota_busca import buscas_disponiveis
from sonda.aplicacao.descobrir_candidatos import ResultadoDescoberta, descobrir_candidatos
from sonda.aplicacao.fazer_backup import fazer_backup
from sonda.aplicacao.gerar_relatorio import gerar_relatorio_outliers, ler_outliers
from sonda.aplicacao.gerenciar_candidatos import (
    CandidatoDesconhecido,
    ResultadoDecisao,
    candidatos_para_decidir,
    decidir,
)
from sonda.aplicacao.gerenciar_lista import (
    CanalForaDaLista,
    CanalJaNaLista,
    adicionar_canal,
    listar_canais,
    remover_canal,
)
from sonda.aplicacao.gerenciar_palavras import (
    PalavraForaDaLista,
    adicionar_palavra,
    listar_palavras,
    remover_palavra,
)
from sonda.aplicacao.planejar_busca import PlanoBusca, planejar_busca
from sonda.aplicacao.portas import RepositorioCandidatos, RepositorioPalavras
from sonda.aplicacao.sugerir_palavras import cadastrar_sugestoes, sugerir_palavras
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.erros import CanalNaoEncontrado, ErroSonda
from sonda.dominio.janelas import Janela, janelas_recentes
from sonda.dominio.modelos import Canal, Outlier
from sonda.dominio.palavras import Idioma, Palavra

SUBCOMANDOS: dict[str, str] = {
    "configurar": "Prepara o app: login do canal (Google).",
    "canal": "Coleta as métricas do meu canal (Analytics API).",
    "descobrir": "Busca canais candidatos por palavras-chave.",
    "candidatos": "Mostra os candidatos a decidir e registra a decisão (aprovar, rejeitar, adiar).",
    "lista": "Mostra e edita a lista de acompanhamento.",
    "palavras": "Mostra e edita as palavras-chave da descoberta.",
    "outliers": "Calcula os outliers dos canais da lista.",
    "relatorio": "Gera os relatórios .md e .csv.",
    "app": "Abre a janela do app (Fase 2: Meu canal).",
}

COMO_ADICIONAR = "poetry run python -m sonda lista adicionar UC..."
COMANDO_LOGIN = "poetry run python -m sonda configurar login"
COMANDO_TENTAR_DE_NOVO = "poetry run python -m sonda canal tentar-de-novo"
COMO_DESCOBRIR = "poetry run python -m sonda descobrir"
COMO_DECIDIR = "poetry run python -m sonda candidatos aprovar|rejeitar|adiar UC... [UC... ...]"
COMO_ADICIONAR_PALAVRA = 'poetry run python -m sonda palavras adicionar "termo" --idioma pt'
ULTIMOS_MESES_PADRAO = 24  # período padrão da varredura (decidido em 29/11/2026)
JANELA_MESES_PADRAO = 3  # trimestre


def _canal(args: argparse.Namespace) -> int:
    if args.acao == "ativar-ctr":
        return _ativar_ctr()
    if args.acao == "ver-ctr":
        return _ver_ctr()
    if args.acao == "baixar-ctr":
        return _baixar_ctr()
    if args.acao == "ver-alcance":
        return _ver_alcance(args.dias)
    if args.acao == "baixar-desempenho":
        return _baixar_desempenho(args.dias)
    if args.acao == "ver-funil":
        return _ver_funil(args.dias)
    if args.acao == "baixar-retencao":
        return _baixar_retencao(args.dias, args.video)
    if args.acao == "ver-retencao":
        return _ver_retencao(args.dias, args.video)
    if args.acao == "baixar-fontes":
        return _baixar_fontes(args.dias, args.video)
    if args.acao == "ver-fontes":
        return _ver_fontes(args.dias, args.video)
    if args.acao == "relatorio":
        return _relatorio_do_canal(args.dias)
    if args.acao == "atualizar":
        return _atualizar(args.dias)
    if args.acao == "tentar-de-novo":
        return _tentar_de_novo(args.dias)
    print(
        "Diga o que fazer. Por enquanto: poetry run python -m sonda canal ativar-ctr, "
        "canal ver-ctr, canal baixar-ctr, canal ver-alcance, canal baixar-desempenho "
        "ou canal ver-funil",
        file=sys.stderr,
    )
    return 1


DIAS_DO_ALCANCE_PADRAO = 28
LARGURA_DO_TITULO = 44


def _ver_alcance(dias: int) -> int:
    painel = ver_alcance(
        composicao.repositorio_alcance(),
        composicao.fonte_de_titulos(),
        dias,
        composicao.limite_poucos_dados(),
    )
    _cabecalho_do_periodo("Alcance", painel, dias)
    if not painel.videos:
        print("Nenhum vídeo teve impressões nesse período.")
        return 0
    print(f"  {'Vídeo':<{LARGURA_DO_TITULO}} {'Impressões':>10} {'Cliques':>8} {'CTR':>7}")
    for video in painel.videos:
        resumo = video.resumo
        marca = "*" if resumo.poucos_dados else " "
        print(
            f"  {_cortar(video.titulo):<{LARGURA_DO_TITULO}} {milhares(resumo.impressoes):>10} "
            f"{milhares(resumo.cliques):>8} {porcentagem(resumo.ctr):>7}{marca}"
        )
    _nota_de_poucos_dados([video.resumo for video in painel.videos])
    if not painel.titulos_disponiveis:
        print("Não consegui buscar os títulos (Data API); mostrei o ID de cada vídeo.")
    return 0


def _cabecalho_do_periodo(rotulo: str, painel: PainelAlcance | PainelFunil, dias: int) -> None:
    """Período realmente coberto pelos dados guardados, com os avisos de histórico curto."""
    periodo = f"{painel.inicio:%d/%m/%Y} a {painel.fim:%d/%m/%Y}"
    print(
        f"{rotulo} dos vídeos de {periodo} "
        f"({painel.dias_cobertos} dias; dados guardados até {painel.fim:%d/%m/%Y})"
    )
    if painel.dias_cobertos < dias:
        print(
            f"Você pediu {dias} dias, mas só há {painel.dias_cobertos} guardados "
            f"(desde {painel.inicio:%d/%m/%Y})."
        )
    primeiro = painel.primeiro_dia_com_impressoes
    if primeiro is not None and primeiro > painel.inicio:
        dias_com_impressoes = (painel.fim - primeiro).days + 1
        print(
            f"Impressões registradas desde {primeiro:%d/%m/%Y} ({dias_com_impressoes} dias); "
            "nos dias anteriores não houve nenhuma."
        )


def _ver_funil(dias: int) -> int:
    painel = ver_funil(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.fonte_de_titulos(),
        dias,
        composicao.limite_poucos_dados(),
    )
    _cabecalho_do_periodo("Funil", painel, dias)
    if not painel.desempenho_baixado:
        print(
            "Ainda não baixei views, retenção e inscritos desse período. Rode: "
            f"poetry run python -m sonda canal baixar-desempenho --dias {dias}"
        )
    if not painel.videos:
        print("Nenhum vídeo teve impressões ou views nesse período.")
        return 0
    print(
        f"  {'Vídeo':<{LARGURA_DO_TITULO}} {'Tipo':<7} {'Impressões':>10} {'CTR':>7} "
        f"{'Views':>7} {'Duração':>8} {'Retenção':>8} {'Inscritos':>9}"
    )
    for video in painel.videos:
        alcance, desempenho = video.alcance, video.desempenho
        marca = "*" if alcance and alcance.poucos_dados else " "
        impressoes = milhares(alcance.impressoes) if alcance else "-"
        ctr = porcentagem(alcance.ctr) if alcance else "-"
        tipo = rotulo_do_tipo(desempenho.tipo) if desempenho else "-"
        print(
            f"  {_cortar(video.titulo):<{LARGURA_DO_TITULO}} {tipo:<7} {impressoes:>10} {ctr:>7}{marca}"
            f"{milhares(desempenho.views) if desempenho else '-':>7} "
            f"{duracao_mmss(desempenho.duracao_media) if desempenho else '-':>8} "
            f"{percentual(desempenho.percentual_medio) if desempenho else '-':>8} "
            f"{milhares(desempenho.inscritos_ganhos) if desempenho else '-':>9}"
        )
    _nota_de_poucos_dados([v.alcance for v in painel.videos if v.alcance])
    if not painel.titulos_disponiveis:
        print("Não consegui buscar os títulos (Data API); mostrei o ID de cada vídeo.")
    return 0


def _nota_de_poucos_dados(resumos: list[ResumoAlcance]) -> None:
    com_poucos_dados = [r for r in resumos if r.poucos_dados]
    if com_poucos_dados:
        limite = com_poucos_dados[0].limite_poucos_dados
        print(f"* Menos de {limite} impressões no período: o CTR ainda diz pouco.")


def _baixar_desempenho(dias: int) -> int:
    resultado = baixar_desempenho(
        composicao.repositorio_alcance(),
        composicao.fonte_de_desempenho(),
        composicao.repositorio_desempenho(),
        dias,
    )
    periodo = f"{resultado.inicio:%d/%m/%Y} a {resultado.fim:%d/%m/%Y}"
    if resultado.videos == 0:
        print(f"Nenhum vídeo teve views de {periodo}.")
        return 0
    videos = "1 vídeo" if resultado.videos == 1 else f"{resultado.videos} vídeos"
    print(f"Baixei o desempenho de {videos} de {periodo}.")
    return 0


def _baixar_retencao(dias: int, video_id: str | None) -> int:
    resultado = baixar_retencao(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.fonte_de_retencao(),
        composicao.repositorio_retencao(),
        dias,
        video_id,
    )
    periodo = f"{resultado.inicio:%d/%m/%Y} a {resultado.fim:%d/%m/%Y}"
    if resultado.pontos == 0:
        print(f"O YouTube não devolveu pontos de retenção do vídeo {resultado.video_id} de {periodo}.")
        return 0
    print(
        f"Baixei a curva de retenção do vídeo {resultado.video_id} "
        f"({resultado.pontos} pontos) de {periodo}."
    )
    return 0


def _baixar_fontes(dias: int, video_id: str | None) -> int:
    resultado = baixar_trafego(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.fonte_de_trafego(),
        composicao.repositorio_trafego(),
        dias,
        video_id,
    )
    periodo = f"{resultado.inicio:%d/%m/%Y} a {resultado.fim:%d/%m/%Y}"
    if resultado.fontes == 0:
        print(f"O YouTube não devolveu fontes de tráfego do vídeo {resultado.video_id} de {periodo}.")
        return 0
    fontes = "1 fonte" if resultado.fontes == 1 else f"{resultado.fontes} fontes"
    print(f"Baixei as fontes de tráfego do vídeo {resultado.video_id} ({fontes}) de {periodo}.")
    return 0


def _ver_fontes(dias: int, video_id: str | None) -> int:
    painel = ver_trafego(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        dias,
        video_id,
    )
    print(f'Fontes de tráfego de "{painel.titulo}"')
    cobertos = (painel.fim - painel.inicio).days + 1
    print(f"Período de {painel.inicio:%d/%m/%Y} a {painel.fim:%d/%m/%Y} ({cobertos} dias)")
    trafego = painel.trafego
    if trafego is None:
        print(
            "Ainda não baixei as fontes deste vídeo nesse período. Rode: poetry run python -m "
            f"sonda canal baixar-fontes --video {painel.video_id} --dias {dias}"
        )
    elif not trafego.fontes:
        print("O YouTube não devolveu fontes de tráfego para este vídeo nesse período.")
    else:
        total = sum(f.views for f in trafego.fontes)
        print(f"  {'Fonte':<{LARGURA_DA_FONTE}} {'Views':>7} {'% das views':>12} {'Minutos':>9}")
        for fonte in trafego.fontes:
            parte = fonte.views / total if total else 0.0
            print(
                f"  {rotulo_da_fonte(fonte.tipo):<{LARGURA_DA_FONTE}} {milhares(fonte.views):>7} "
                f"{porcentagem(parte):>12} {milhares(fonte.minutos_assistidos):>9}"
            )
    if not painel.titulos_disponiveis:
        print("Não consegui buscar os títulos (Data API); mostrei o ID do vídeo.")
    return 0


def _relatorio_do_canal(dias: int) -> int:
    resultado = gerar_relatorio_canal(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        composicao.fonte_de_titulos(),
        composicao.gravador_do_relatorio_do_canal(),
        dias,
        composicao.agora().astimezone(),
        composicao.limite_poucos_dados(),
    )
    videos = "1 vídeo" if resultado.videos == 1 else f"{resultado.videos} vídeos"
    print(f"Relatório do canal gerado ({videos}).")
    for caminho in resultado.caminhos:
        print(f"  {caminho}")
    if resultado.pendencias:
        falta = "Falta 1 dado" if resultado.pendencias == 1 else f"Faltam {resultado.pendencias} dados"
        print(
            f"{falta} no relatório (retenção, fontes ou desempenho ainda não baixados); "
            "a seção \"O que falta baixar\" traz os comandos."
        )
    return 0


def _app(args: argparse.Namespace) -> int:
    from sonda.apresentacao import app  # só aqui: os outros comandos não carregam o NiceGUI

    return app.abrir()


def _atualizar(dias: int) -> int:
    print(f"Atualizando o canal ({dias} dias)...")
    resultado = atualizar_canal(
        composicao.relatorios_em_lote(),
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        dias,
        print,
    )
    _resumo_da_atualizacao(resultado)
    return 0


def _resumo_da_atualizacao(resultado: ResultadoAtualizacao) -> None:
    alcance = resultado.alcance
    print("Pronto.")
    if alcance.dias_novos == 0:
        print(f"  Alcance: nenhum dia novo ({alcance.dias_ja_guardados} já guardados).")
    else:
        novos = "1 dia novo" if alcance.dias_novos == 1 else f"{alcance.dias_novos} dias novos"
        ja = alcance.dias_ja_guardados
        guardados = "1 já estava guardado" if ja == 1 else f"{ja} já estavam guardados"
        print(f"  Alcance: {novos}; {guardados}.")
    desempenho = resultado.desempenho
    periodo = f"{desempenho.inicio:%d/%m/%Y} a {desempenho.fim:%d/%m/%Y}"
    videos = "1 vídeo" if desempenho.videos == 1 else f"{desempenho.videos} vídeos"
    print(f"  Desempenho: {videos} de {periodo}.")
    if resultado.videos:
        print(f"  Retenção: {resultado.retencoes} de {resultado.videos} vídeos.")
        print(f"  Fontes de tráfego: {resultado.fontes} de {resultado.videos} vídeos.")
    else:
        print("  Nenhum vídeo teve views no período: retenção e fontes de tráfego não foram baixadas.")
    if resultado.videos_fora_do_limite:
        print(
            f"Só os {LIMITE_DE_VIDEOS} mais vistos entram na retenção e nas fontes; "
            f"{resultado.videos_fora_do_limite} ficaram de fora."
        )
    if resultado.falhas:
        _imprimir_falhas(resultado.falhas, "não foram baixados")
        print(f"Para tentar de novo só o que falhou: {COMANDO_TENTAR_DE_NOVO}")
    print("Para gerar o relatório: poetry run python -m sonda canal relatorio")


def _imprimir_falhas(falhas: list[Falha], situacao: str) -> None:
    print(f"{len(falhas)} itens {situacao}:")
    for mensagem in dict.fromkeys(falha.mensagem for falha in falhas):
        quais = sorted({f"{f.etapa} de {f.video_id}" for f in falhas if f.mensagem == mensagem})
        print(f"  - {mensagem} ({', '.join(quais)})")


def _tentar_de_novo(dias: int) -> int:
    print(f"Tentando de novo só o que falta ({dias} dias)...")
    resultado = completar_canal(
        composicao.fonte_de_analytics(),
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.repositorio_trafego(),
        dias,
        print,
    )
    if resultado.videos == 0:
        print(
            f"Nada a baixar: os {resultado.ja_completos} vídeos mais vistos já tinham retenção e fontes."
        )
    else:
        baixadas = "1 baixada" if resultado.retencoes == 1 else f"{resultado.retencoes} baixadas"
        print("Pronto.")
        print(f"  Retenção: {baixadas}.")
        baixada = "1 baixada" if resultado.fontes == 1 else f"{resultado.fontes} baixadas"
        print(f"  Fontes de tráfego: {baixada}.")
        if resultado.ja_completos:
            ja = resultado.ja_completos
            print(f"  {ja} já estava completo." if ja == 1 else f"  {ja} já estavam completos.")
    if resultado.videos_fora_do_limite:
        print(
            f"Só os {LIMITE_DE_VIDEOS} mais vistos entram na retenção e nas fontes; "
            f"{resultado.videos_fora_do_limite} ficaram de fora."
        )
    if resultado.falhas:
        _imprimir_falhas(resultado.falhas, "continuam sem baixar")
        print(f"Para tentar outra vez: {COMANDO_TENTAR_DE_NOVO}")
        return 1
    print("Para gerar o relatório: poetry run python -m sonda canal relatorio")
    return 0


LARGURA_DA_FONTE = 34
LARGURA_DA_BARRA = 20


def _ver_retencao(dias: int, video_id: str | None) -> int:
    painel = ver_retencao(
        composicao.repositorio_alcance(),
        composicao.repositorio_desempenho(),
        composicao.repositorio_retencao(),
        composicao.fonte_de_titulos(),
        dias,
        video_id,
    )
    duracao = f" ({duracao_mmss(painel.duracao.total_seconds())})" if painel.duracao else ""
    print(f'Retenção de "{painel.titulo}"{duracao}')
    cobertos = (painel.fim - painel.inicio).days + 1
    print(f"Período de {painel.inicio:%d/%m/%Y} a {painel.fim:%d/%m/%Y} ({cobertos} dias)")
    curva = painel.curva
    if curva is None:
        print(
            "Ainda não baixei a retenção deste vídeo nesse período. Rode: poetry run python -m "
            f"sonda canal baixar-retencao --video {painel.video_id} --dias {dias}"
        )
    elif not curva.pontos:
        print("O YouTube não devolveu pontos de retenção para este vídeo nesse período.")
    else:
        _imprimir_curva(curva, painel.duracao.total_seconds() if painel.duracao else None)
    if not painel.titulos_disponiveis:
        print("Não consegui buscar os títulos (Data API); mostrei o ID do vídeo.")
    return 0


def _imprimir_curva(curva: CurvaDeRetencao, duracao: float | None) -> None:
    print(f"  {'Momento':<18} {'Ainda assistindo':<{LARGURA_DA_BARRA + 6}} vs. parecidos")
    for rotulo, razao in momentos_da_curva(duracao):
        audiencia = audiencia_em(curva, razao)
        barra = "█" * round(min(audiencia, 1.0) * LARGURA_DA_BARRA)
        relativo = _relativo_perto_de(curva, razao)
        print(
            f"  {rotulo:<18} {barra:<{LARGURA_DA_BARRA}} {audiencia * 100:>4.0f}% "
            f"{'-' if relativo is None else f'{relativo * 100:.0f}':>12}"
        )
    queda = maior_queda(curva)
    if queda is not None:
        inicio, fim, tamanho = queda
        print(
            f"Maior queda: entre {momento_do_video(inicio, duracao)} e {momento_do_video(fim, duracao)} "
            f"({tamanho * 100:.0f} pontos de audiência)"
        )
    print("vs. parecidos: 50 = mediana dos vídeos de duração parecida; acima de 50 retém melhor.")
    if duracao is None:
        print("Sem a duração do vídeo (Data API), mostrei as posições em % do vídeo.")


def _relativo_perto_de(curva: CurvaDeRetencao, razao: float) -> float | None:
    mais_perto = min(curva.pontos, key=lambda p: abs(p.razao_do_video - razao))
    return mais_perto.desempenho_relativo


def _cortar(titulo: str) -> str:
    if len(titulo) <= LARGURA_DO_TITULO:
        return titulo
    return titulo[: LARGURA_DO_TITULO - 1].rstrip() + "…"


def _baixar_ctr() -> int:
    servico = composicao.relatorios_em_lote()
    resultado = baixar_alcance(servico, servico, composicao.repositorio_alcance())
    if resultado.dias_novos == 0:
        print(f"Nada novo: os {resultado.dias_ja_guardados} dias já estavam guardados.")
        return 0
    dias = "1 dia novo" if resultado.dias_novos == 1 else f"{resultado.dias_novos} dias novos"
    print(f"Baixei {dias} de impressões e CTR ({resultado.linhas_novas} linhas).")
    if resultado.dias_ja_guardados:
        ja = resultado.dias_ja_guardados
        print(f"{ja} já estava guardado." if ja == 1 else f"{ja} já estavam guardados.")
    return 0


def _ativar_ctr() -> int:
    resultado = ativar_relatorio_de_alcance(composicao.gerenciador_de_jobs())
    if resultado.criado:
        print("Relatório de impressões e CTR ativado.")
        print("O primeiro relatório do YouTube aparece em até 24 horas; depois sai um por dia.")
    else:
        print("O relatório de impressões e CTR já estava ativado. Nada foi criado.")
    return 0


def _ver_ctr() -> int:
    consulta = consultar_relatorios_de_alcance(composicao.gerenciador_de_jobs())
    if not consulta.relatorios:
        print("Ainda não saiu nenhum relatório. O primeiro vem em até 24 horas da criação do job.")
        return 0
    quantidade = len(consulta.relatorios)
    rotulo = "1 relatório" if quantidade == 1 else f"{quantidade} relatórios"
    print(f"O YouTube já gerou {rotulo} de impressões e CTR (períodos em UTC):")
    for relatorio in consulta.relatorios:
        periodo = f"{_data_hora(relatorio.inicio)} a {_data_hora(relatorio.fim)}"
        print(f"  {periodo} (pronto em {_data_hora(relatorio.pronto_em.astimezone())})")
    return 0


def _data_hora(momento: datetime) -> str:
    return momento.strftime("%d/%m/%Y %H:%M")


def _configurar(args: argparse.Namespace) -> int:
    if args.acao == "poucos-dados":
        return _configurar_poucos_dados(args.valor, args.padrao)
    if args.acao == "backup":
        return _configurar_backup()
    if args.acao != "login":
        return _mostrar_estado_da_configuracao()
    print("Vou abrir o navegador para o login do canal. Entre com a conta do canal.")
    print('Se o Google disser "app não verificado": clique em Avançado e depois em Acessar Sonda.')
    composicao.fazer_login()
    print("Login feito. No modo de teste do Google ele vale por 7 dias; depois, repita este comando.")
    return 0


def _configurar_backup() -> int:
    info = fazer_backup(composicao.copiador_do_banco(), composicao.agora())
    print(f"Backup salvo em: {info.caminho} ({tamanho_de_arquivo(info.tamanho)})")
    print("Só o banco foi copiado (nunca config/segredos). Nenhum backup é apagado sozinho.")
    return 0


def _configurar_poucos_dados(valor: int | None, padrao: bool) -> int:
    ajustes = composicao.repositorio_ajustes()
    if padrao:
        restaurar_limite_poucos_dados(ajustes)
    elif valor is not None:
        definir_limite_poucos_dados(ajustes, valor)
    limite = composicao.limite_poucos_dados()
    origem = "valor padrão" if limite == LIMITE_POUCOS_DADOS else "ajustado por você"
    print(f"Poucos dados: abaixo de {limite} impressões ({origem}).")
    print("O CTR de um vídeo com menos impressões que isso leva um asterisco (*): ainda diz pouco.")
    if limite != LIMITE_POUCOS_DADOS:
        print(
            f"Para voltar ao valor de fábrica ({LIMITE_POUCOS_DADOS}): "
            "poetry run python -m sonda configurar poucos-dados --padrao"
        )
    return 0


def _mostrar_estado_da_configuracao() -> int:
    estado = composicao.estado_da_configuracao()
    print("Estado da configuração:")
    print(_linha_de_estado(estado.chave, "Chave da Data API", "falta salvar a chave em config/segredos/"))
    if estado.clientes > 1:
        detalhe = "há mais de um client_secret*.json em config/segredos/; deixe só um"
    else:
        detalhe = "falta o JSON do client OAuth (client_secret*.json) em config/segredos/"
    print(_linha_de_estado(estado.clientes == 1, "Client OAuth", detalhe))
    print(
        _linha_de_estado(
            estado.login,
            "Login do canal",
            f"rode: {COMANDO_LOGIN}",
            "no modo de teste do Google vale 7 dias; se vencer, repita o login",
        )
    )
    return 0 if estado.tudo_pronto else 1


def _linha_de_estado(pronto: bool, nome: str, se_falta: str, se_ok: str = "") -> str:
    if pronto:
        return f"  [ok] {nome}" + (f" ({se_ok})" if se_ok else "")
    return f"  [falta] {nome}: {se_falta}"


def _outliers(args: argparse.Namespace) -> int:
    canais = [Canal(canal_id, canal_id) for canal_id in args.canal] or listar_canais(
        composicao.repositorio_lista()
    )
    if not canais:
        print(
            f"A lista de acompanhamento está vazia. Adicione canais com: {COMO_ADICIONAR}",
            file=sys.stderr,
        )
        return 1
    leitura = ler_outliers(
        composicao.fonte_de_videos(),
        canais,
        composicao.configuracao().limiares,
        datetime.now(UTC),
        _leituras_a_guardar(args),
    )
    if not leitura.outliers:
        print("Nenhum outlier encontrado.")
    for outlier in leitura.outliers:
        print(_linha(outlier))
    return 0


def _leituras_a_guardar(args: argparse.Namespace):
    """A leitura guardada (que o app mostra) é a da lista inteira; canal avulso não a substitui."""
    return None if args.canal else composicao.repositorio_leitura_outliers()


def _relatorio(args: argparse.Namespace) -> int:
    canais = [Canal(canal_id, canal_id) for canal_id in args.canal]
    canais = canais or listar_canais(composicao.repositorio_lista())
    if not canais:
        print(
            f"A lista de acompanhamento está vazia. Adicione canais com: {COMO_ADICIONAR}",
            file=sys.stderr,
        )
        return 1
    resultado = gerar_relatorio_outliers(
        composicao.fonte_de_videos(),
        composicao.gravador_de_relatorios(),
        canais,
        composicao.configuracao().limiares,
        composicao.agora().astimezone(),
        _leituras_a_guardar(args),
    )
    if resultado.quantidade == 0:
        print("Nenhum outlier encontrado; o relatório foi gerado mesmo assim.")
    else:
        rotulo = "1 outlier" if resultado.quantidade == 1 else f"{resultado.quantidade} outliers"
        print(f"Relatório gerado ({rotulo}).")
    for caminho in resultado.caminhos:
        print(f"  {caminho}")
    return 0


def _linha(outlier: Outlier) -> str:
    video = outlier.video
    views = f"{video.views:,}".replace(",", ".")
    data = video.publicado_em.strftime("%d/%m/%Y")
    return (
        f"{outlier.razao:6.1f}x  {video.tipo:<6} {views:>12} views  {data}  "
        f"[{video.canal_nome}] {video.titulo}\n"
        f"{'':9}https://youtu.be/{video.id}"
    )


def _lista(args: argparse.Namespace) -> int:
    repositorio = composicao.repositorio_lista()
    if args.acao == "adicionar":
        fonte = composicao.fonte_de_canais()
        return _para_cada_canal(
            args.canal_ids,
            lambda canal_id: adicionar_canal(repositorio, fonte, canal_id),
            "Adicionado",
            (CanalJaNaLista, CanalNaoEncontrado),
        )
    if args.acao == "remover":
        return _para_cada_canal(
            args.canal_ids,
            lambda canal_id: remover_canal(repositorio, canal_id),
            "Removido",
            (CanalForaDaLista,),
        )
    canais = listar_canais(repositorio)
    if not canais:
        print(f"A lista está vazia. Adicione canais com: {COMO_ADICIONAR}")
    for canal in canais:
        print(_descrever(canal))
    return 0


def _para_cada_canal(
    canal_ids: Sequence[str],
    operacao: Callable[[str], Canal],
    rotulo: str,
    erros_por_canal: tuple[type[ErroSonda], ...],
) -> int:
    """Aplica a operação a cada ID por conta própria: um que falha não impede os outros.

    Os erros próprios de um canal são listados ao fim; qualquer outro erro (como a cota
    acabar) interrompe tudo, porque os próximos falhariam do mesmo jeito.
    """
    falhas: list[str] = []
    for canal_id in dict.fromkeys(canal_ids):
        try:
            canal = operacao(canal_id)
        except erros_por_canal as erro:
            falhas.append(str(erro))
            continue
        print(f"{rotulo}: {_descrever(canal)}")
    for falha in falhas:
        print(falha, file=sys.stderr)
    return 1 if falhas else 0


def _descrever(canal: Canal) -> str:
    return f"{canal.id}  {canal.nome}"


def _descobrir(args: argparse.Namespace) -> int:
    palavras = _palavras_da_varredura(args.idioma, args.palavra)
    agora = composicao.agora()
    janelas = janelas_recentes(agora.date(), args.ultimos_meses, args.janela_meses)
    cota = composicao.configuracao().cota
    disponiveis = buscas_disponiveis(
        composicao.registro_consumo(), cota.limite_buscas_dia, cota.margem_seguranca, agora
    )
    plano = planejar_busca(palavras, janelas, disponiveis)
    print(
        _resumo_do_plano(
            plano, palavras, janelas, args.janela_meses, cota.limite_buscas_dia, cota.margem_seguranca
        )
    )
    plano.exigir_que_caiba()
    if not args.sim and not _confirmou():
        print("Cancelado. Nenhuma busca foi feita.")
        return 0
    resultado = descobrir_candidatos(
        fonte_busca=composicao.fonte_de_busca(),
        fonte_candidatos=composicao.fonte_de_candidatos(),
        candidatos=composicao.repositorio_candidatos(),
        lista=composicao.repositorio_lista(),
        palavras=palavras,
        janelas=janelas,
        buscas_disponiveis=disponiveis,
        idade_minima_dias=composicao.configuracao().limiares.idade_minima_dias,
        agora=agora,
        minimo_termos=args.minimo_termos,
    )
    print(_resumo_do_resultado(resultado))
    return 0


def _palavras_da_varredura(idioma: Idioma | None, termo: str | None) -> list[Palavra]:
    palavras = listar_palavras(composicao.repositorio_palavras(), idioma)
    onde = f" em {idioma}" if idioma else ""
    if termo is not None:
        procurado = " ".join(termo.split()).casefold()
        palavras = [palavra for palavra in palavras if palavra.termo.casefold() == procurado]
        if not palavras:
            raise PalavraForaDaLista(f"A palavra '{termo}' não está cadastrada{onde}.")
    if not palavras:
        raise PalavraForaDaLista(
            f"Nenhuma palavra cadastrada{onde}. Adicione com: {COMO_ADICIONAR_PALAVRA}"
        )
    return palavras


def _resumo_do_plano(
    plano: PlanoBusca,
    palavras: Sequence[Palavra],
    janelas: Sequence[Janela],
    janela_meses: int,
    limite_diario: int,
    margem_seguranca: float,
) -> str:
    de = janelas[0].inicio.strftime("%d/%m/%Y")
    ate = janelas[-1].fim.strftime("%d/%m/%Y")
    return (
        f"Palavras: {len(palavras)} | Janelas: {len(janelas)} "
        f"(de {de} a {ate}, de {janela_meses} em {janela_meses} meses)\n"
        f"Vai gastar {_buscas(plano.buscas)}. Hoje restam {plano.disponiveis} "
        f"(limite {limite_diario}, margem de segurança de {margem_seguranca:.0%})."
    )


def _buscas(quantidade: int) -> str:
    return f"{quantidade} busca" if quantidade == 1 else f"{quantidade} buscas"


def _perguntar(pergunta: str) -> str:
    """Lê uma resposta; sem terminal para responder (entrada fechada), conta como vazia."""
    try:
        return input(pergunta)
    except EOFError:
        return ""


def _confirmou() -> bool:
    return _perguntar("Continuar? [s/N] ").strip().casefold() in {"s", "sim"}


def _resumo_do_resultado(resultado: ResultadoDescoberta) -> str:
    linhas = [f"\nPronto: {_buscas(resultado.buscas_feitas)} feitas."]
    if resultado.registrados:
        ordenados = sorted(resultado.registrados, key=lambda c: c.razao, reverse=True)
        linhas.append(f"{len(ordenados)} candidato(s) novo(s) ou atualizado(s):\n")
        linhas.extend(_linha_candidato(candidato) for candidato in ordenados)
        linhas.append(f"\n{_como_decidir()}")
    else:
        linhas.append("Nenhum candidato novo.")
    if resultado.sem_inscritos:
        nomes = ", ".join(canal.nome for canal in resultado.sem_inscritos)
        linhas.append(f"\nCanais sem inscritos visíveis (ficaram de fora): {nomes}")
    return "\n".join(linhas)


# (decisão, rótulo no passado, o que o comando faz). A diferença entre rejeitar e adiar precisa
# ficar clara: rejeitar é para sempre; adiar só empurra a decisão para depois.
DECISOES: dict[str, tuple[Decisao, str, str]] = {
    "aprovar": (Decisao.APROVADO, "Aprovado", "o canal entra na lista de acompanhamento"),
    "rejeitar": (
        Decisao.REJEITADO,
        "Rejeitado",
        "descarta o canal para sempre; ele nunca mais volta como candidato",
    ),
    "adiar": (
        Decisao.ADIADO,
        "Adiado",
        "deixa para decidir depois; o canal continua na fila de candidatos",
    ),
}


def _como_decidir() -> str:
    legenda = [f"  {acao:<9}{explicacao}" for acao, (_, _, explicacao) in DECISOES.items()]
    return "\n".join([f"Decida com: {COMO_DECIDIR}", *legenda])


def _efeito(acao: str, resultado: ResultadoDecisao) -> str:
    """O que aconteceu de fato, para a mensagem depois de decidir."""
    if acao == "aprovar":
        if resultado.entrou_na_lista:
            return "entrou na lista de acompanhamento"
        return "já estava na lista de acompanhamento"
    if acao == "rejeitar":
        efeito = "descartado para sempre: não volta como candidato"
    else:
        efeito = "fica para decidir depois: continua na fila de candidatos"
    return f"{efeito}; saiu da lista de acompanhamento" if resultado.saiu_da_lista else efeito


def _candidatos(args: argparse.Namespace) -> int:
    repositorio = composicao.repositorio_candidatos()
    if args.acao in DECISOES:
        return _decidir_varios(repositorio, args.acao, args.canal_ids)
    a_decidir = candidatos_para_decidir(repositorio)
    if not a_decidir:
        print(f"Nenhum candidato a decidir. Rode: {COMO_DESCOBRIR}")
    for candidato in a_decidir:
        print(_linha_candidato(candidato))
    if a_decidir:
        print(f"\n{_como_decidir()}")
    return 0


def _decidir_varios(repositorio: RepositorioCandidatos, acao: str, canal_ids: Sequence[str]) -> int:
    """Cada ID é decidido por conta própria: um desconhecido não impede os outros."""
    decisao, rotulo, _ = DECISOES[acao]
    lista = composicao.repositorio_lista()
    desconhecidos: list[str] = []
    for canal_id in dict.fromkeys(canal_ids):
        try:
            resultado = decidir(repositorio, lista, canal_id, decisao)
        except CandidatoDesconhecido:
            desconhecidos.append(canal_id)
            continue
        print(f"{rotulo}: {_descrever(resultado.candidato.canal)} ({_efeito(acao, resultado)})")
    if desconhecidos:
        ids = ", ".join(desconhecidos)
        print(f"Não estão entre os candidatos (nada foi feito com eles): {ids}", file=sys.stderr)
        return 1
    return 0


def _linha_candidato(candidato: Candidato) -> str:
    adiado = "  (adiado)" if candidato.decisao is Decisao.ADIADO else ""
    return (
        f"{candidato.razao:6.1f}x  {_descrever(candidato.canal)}{adiado}\n"
        f"{'':9}{candidato.video_titulo}\n"
        f"{'':9}https://youtu.be/{candidato.video_id}\n"
        f"{'':9}termos: {', '.join(candidato.termos)}"
    )


def _palavras(args: argparse.Namespace) -> int:
    repositorio = composicao.repositorio_palavras()
    if args.acao == "sugerir":
        return _sugerir_palavras(repositorio, args)
    if args.acao == "adicionar":
        palavra = adicionar_palavra(repositorio, args.termo, args.idioma)
        print(f"Adicionada: {_descrever_palavra(palavra)}")
    elif args.acao == "remover":
        palavra = remover_palavra(repositorio, args.termo, args.idioma)
        print(f"Removida: {_descrever_palavra(palavra)}")
    else:
        palavras = listar_palavras(repositorio, args.filtro_idioma)
        if not palavras:
            print(f"Nenhuma palavra cadastrada. Adicione com: {COMO_ADICIONAR_PALAVRA}")
        for palavra in palavras:
            print(_descrever_palavra(palavra))
    return 0


def _sugerir_palavras(repositorio: RepositorioPalavras, args: argparse.Namespace) -> int:
    canais = listar_canais(composicao.repositorio_lista())
    if not canais:
        print(
            f"A lista de acompanhamento está vazia. Adicione canais com: {COMO_ADICIONAR}",
            file=sys.stderr,
        )
        return 1
    sugestoes = sugerir_palavras(
        composicao.fonte_de_videos(),
        canais,
        repositorio,
        composicao.configuracao().limiares,
        composicao.agora(),
        args.minimo_titulos,
        args.maximo,
    )
    if not sugestoes:
        print(
            "Nenhuma sugestão: nenhuma palavra nova apareceu em "
            f"{_titulos(args.minimo_titulos)} ou mais dos outliers longos da lista."
        )
        return 0
    print(f"Sugestões (palavras que aparecem em {_titulos(args.minimo_titulos)} ou mais dos")
    print("títulos dos outliers longos da lista; [pt?] = idioma incerto, confira):")
    for numero, sugestao in enumerate(sugestoes, start=1):
        idioma = f"[{sugestao.idioma}]" if sugestao.idioma else "[pt?]"
        print(f"  {numero}. {sugestao.termo}  {idioma}  ({_titulos(sugestao.titulos)})")
    numeros, ignorados = _ler_numeros(
        _perguntar("Quais cadastrar? Números separados por espaço (Enter = nenhuma): ")
    )
    if not numeros and not ignorados:
        print("Nada foi cadastrado.")
        return 0
    resultado = cadastrar_sugestoes(repositorio, sugestoes, numeros)
    for palavra in resultado.cadastradas:
        print(f"Cadastrada: {_descrever_palavra(palavra)}")
    if resultado.ja_existiam:
        print(f"Já estavam cadastradas: {', '.join(resultado.ja_existiam)}")
    descartados = [str(numero) for numero in resultado.invalidos] + ignorados
    if descartados:
        print(f"Ignorados (não são números da lista): {', '.join(descartados)}")
    return 0


def _titulos(quantidade: int) -> str:
    return "1 título" if quantidade == 1 else f"{quantidade} títulos"


def _ler_numeros(resposta: str) -> tuple[list[int], list[str]]:
    """Separa o que foi digitado em números e em pedaços que não são número."""
    pedacos = [pedaco for pedaco in re.split(r"[,\s]+", resposta.strip()) if pedaco]
    numeros = [int(pedaco) for pedaco in pedacos if pedaco.isdecimal()]
    return numeros, [pedaco for pedaco in pedacos if not pedaco.isdecimal()]


def _descrever_palavra(palavra: Palavra) -> str:
    return f"[{palavra.idioma}] {palavra.termo}"


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sonda",
        description="Sonda o canal e o nicho para ajudar a escolher o próximo vídeo.",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True, metavar="comando")
    for nome, ajuda in SUBCOMANDOS.items():
        subparser = subparsers.add_parser(nome, help=ajuda, description=ajuda)
    outliers = subparsers.choices["outliers"]
    outliers.add_argument(
        "--canal",
        action="append",
        default=[],
        help="ID do canal (UC...); pode repetir. Sem ele, usa a lista de acompanhamento.",
    )
    outliers.set_defaults(executar=_outliers)
    relatorio = subparsers.choices["relatorio"]
    relatorio.add_argument(
        "--canal",
        action="append",
        default=[],
        help="ID do canal (UC...); pode repetir. Sem ele, usa a lista de acompanhamento.",
    )
    relatorio.set_defaults(executar=_relatorio)
    canal = subparsers.choices["canal"]
    canal.set_defaults(executar=_canal)
    subparsers.choices["app"].set_defaults(executar=_app)
    acoes_canal = canal.add_subparsers(dest="acao", metavar="acao")
    ajuda_ctr = "Ativa o relatório diário de impressões e CTR das miniaturas (Reporting API)."
    acoes_canal.add_parser("ativar-ctr", help=ajuda_ctr, description=ajuda_ctr)
    ajuda_ver = "Mostra quais relatórios de impressões e CTR o YouTube já gerou (só consulta)."
    acoes_canal.add_parser("ver-ctr", help=ajuda_ver, description=ajuda_ver)
    ajuda_baixar = (
        "Baixa e guarda no banco os relatórios de impressões e CTR que ainda faltam "
        "(só os dias novos)."
    )
    acoes_canal.add_parser("baixar-ctr", help=ajuda_baixar, description=ajuda_baixar)
    ajuda_alcance = (
        "Mostra impressões, cliques e CTR por vídeo, lendo o que já foi baixado "
        "(só 1 unidade de cota da Data API para os títulos)."
    )
    ver_alcance_parser = acoes_canal.add_parser(
        "ver-alcance", help=ajuda_alcance, description=ajuda_alcance
    )
    ver_alcance_parser.add_argument(
        "--dias",
        type=_inteiro_positivo,
        default=DIAS_DO_ALCANCE_PADRAO,
        help=f"Quantos dias olhar, até o último dia guardado (padrão: {DIAS_DO_ALCANCE_PADRAO}).",
    )
    ajuda_baixar_desempenho = (
        "Baixa views, tempo assistido, retenção e inscritos por vídeo (Analytics API), "
        "no mesmo período do alcance guardado."
    )
    baixar_desempenho_parser = acoes_canal.add_parser(
        "baixar-desempenho", help=ajuda_baixar_desempenho, description=ajuda_baixar_desempenho
    )
    ajuda_funil = (
        "Mostra o funil por vídeo (impressões, CTR, views, duração, retenção, inscritos), "
        "lendo o que já foi baixado (só 1 unidade de cota da Data API para os títulos)."
    )
    ver_funil_parser = acoes_canal.add_parser("ver-funil", help=ajuda_funil, description=ajuda_funil)
    ajuda_baixar_retencao = (
        "Baixa a curva de retenção de um vídeo (Analytics API), no mesmo período do alcance "
        "guardado. Sem --video, usa o mais visto."
    )
    baixar_retencao_parser = acoes_canal.add_parser(
        "baixar-retencao", help=ajuda_baixar_retencao, description=ajuda_baixar_retencao
    )
    ajuda_ver_retencao = (
        "Mostra a curva de retenção de um vídeo nos momentos-chave, lendo o que já foi baixado "
        "(só 1 unidade de cota da Data API para o título e a duração). Sem --video, usa o mais visto."
    )
    ver_retencao_parser = acoes_canal.add_parser(
        "ver-retencao", help=ajuda_ver_retencao, description=ajuda_ver_retencao
    )
    ajuda_atualizar = (
        "Atualiza tudo de uma vez: alcance (só os dias novos), desempenho e, para os vídeos mais "
        f"vistos (até {LIMITE_DE_VIDEOS}), retenção e fontes de tráfego."
    )
    atualizar_parser = acoes_canal.add_parser(
        "atualizar", help=ajuda_atualizar, description=ajuda_atualizar
    )
    ajuda_tentar_de_novo = (
        "Tenta de novo só o que faltou: baixa a retenção e as fontes de tráfego dos vídeos mais "
        "vistos que ainda não têm (não baixa alcance nem desempenho)."
    )
    tentar_de_novo_parser = acoes_canal.add_parser(
        "tentar-de-novo", help=ajuda_tentar_de_novo, description=ajuda_tentar_de_novo
    )
    ajuda_relatorio_canal = (
        "Gera o relatório do canal (.md e .csv) com funil, retenção e fontes de tráfego, lendo o "
        "que já foi baixado (só 1 unidade de cota da Data API para títulos e durações)."
    )
    relatorio_canal_parser = acoes_canal.add_parser(
        "relatorio", help=ajuda_relatorio_canal, description=ajuda_relatorio_canal
    )
    ajuda_baixar_fontes = (
        "Baixa as fontes de tráfego de um vídeo (Analytics API), no mesmo período do alcance "
        "guardado. Sem --video, usa o mais visto."
    )
    baixar_fontes_parser = acoes_canal.add_parser(
        "baixar-fontes", help=ajuda_baixar_fontes, description=ajuda_baixar_fontes
    )
    ajuda_ver_fontes = (
        "Mostra de onde vieram as views de um vídeo, lendo o que já foi baixado "
        "(só 1 unidade de cota da Data API para o título). Sem --video, usa o mais visto."
    )
    ver_fontes_parser = acoes_canal.add_parser(
        "ver-fontes", help=ajuda_ver_fontes, description=ajuda_ver_fontes
    )
    for parser_de_video in (
        baixar_retencao_parser,
        ver_retencao_parser,
        baixar_fontes_parser,
        ver_fontes_parser,
    ):
        parser_de_video.add_argument(
            "--video", default=None, help="ID do vídeo (padrão: o mais visto do período)."
        )
    for parser_do_periodo in (
        baixar_desempenho_parser,
        ver_funil_parser,
        baixar_retencao_parser,
        ver_retencao_parser,
        baixar_fontes_parser,
        ver_fontes_parser,
        relatorio_canal_parser,
        atualizar_parser,
        tentar_de_novo_parser,
    ):
        parser_do_periodo.add_argument(
            "--dias",
            type=_inteiro_positivo,
            default=DIAS_DO_ALCANCE_PADRAO,
            help=f"Quantos dias olhar, até o último dia guardado (padrão: {DIAS_DO_ALCANCE_PADRAO}).",
        )
    configurar = subparsers.choices["configurar"]
    configurar.set_defaults(executar=_configurar)
    acoes_configurar = configurar.add_subparsers(dest="acao", metavar="acao")
    ajuda_login = "Abre o navegador para o login do canal e guarda o token."
    acoes_configurar.add_parser("login", help=ajuda_login, description=ajuda_login)
    ajuda_poucos_dados = (
        "Mostra ou muda a partir de quantas impressões o CTR deixa de levar o aviso de "
        "'poucos dados' (padrão de fábrica: 100)."
    )
    poucos_dados = acoes_configurar.add_parser(
        "poucos-dados", help=ajuda_poucos_dados, description=ajuda_poucos_dados
    )
    escolha = poucos_dados.add_mutually_exclusive_group()
    escolha.add_argument(
        "valor", nargs="?", type=int, default=None,
        help="Novo limite, em impressões (sem valor, só mostra o atual).",
    )
    escolha.add_argument(
        "--padrao", action="store_true", help="Volta ao valor de fábrica."
    )
    ajuda_backup = "Copia o banco (dados/sonda.db) para dados/backups/, sem sobrescrever nenhum backup."
    acoes_configurar.add_parser("backup", help=ajuda_backup, description=ajuda_backup)
    _configurar_lista(subparsers.choices["lista"])
    _configurar_palavras(subparsers.choices["palavras"])
    _configurar_candidatos(subparsers.choices["candidatos"])
    _configurar_descobrir(subparsers.choices["descobrir"])
    return parser


def _configurar_lista(lista: argparse.ArgumentParser) -> None:
    lista.set_defaults(executar=_lista)
    acoes = lista.add_subparsers(dest="acao", metavar="acao")
    for acao, ajuda in {
        "adicionar": "Valida o canal na Data API (1 unidade de cota) e o adiciona.",
        "remover": "Tira o canal da lista.",
    }.items():
        subparser = acoes.add_parser(acao, help=ajuda, description=ajuda)
        subparser.add_argument(
            "canal_ids", nargs="+", metavar="UC...", help="Um ou mais IDs de canal (UC...)."
        )


def _inteiro_positivo(texto: str) -> int:
    try:
        valor = int(texto)
    except ValueError:
        valor = 0
    if valor < 1:
        raise argparse.ArgumentTypeError(f"'{texto}' não serve: use um número inteiro de 1 em diante.")
    return valor


def _configurar_descobrir(descobrir: argparse.ArgumentParser) -> None:
    descobrir.set_defaults(executar=_descobrir)
    descobrir.add_argument(
        "--ultimos-meses",
        type=_inteiro_positivo,
        default=ULTIMOS_MESES_PADRAO,
        help=f"Período da varredura, em meses (padrão: {ULTIMOS_MESES_PADRAO}).",
    )
    descobrir.add_argument(
        "--janela-meses",
        type=_inteiro_positivo,
        default=JANELA_MESES_PADRAO,
        help=f"Tamanho de cada janela de data, em meses (padrão: {JANELA_MESES_PADRAO}).",
    )
    descobrir.add_argument("--idioma", type=_idioma, help="Usa só as palavras desse idioma.")
    descobrir.add_argument("--palavra", help="Usa só esta palavra cadastrada (bom para testar).")
    descobrir.add_argument(
        "--minimo-termos",
        type=_inteiro_positivo,
        default=1,
        help="Corta canais que apareceram em menos termos distintos (padrão: 1, não corta).",
    )
    descobrir.add_argument(
        "--sim", action="store_true", help="Não pergunta antes de gastar a cota de busca."
    )


def _configurar_candidatos(candidatos: argparse.ArgumentParser) -> None:
    candidatos.set_defaults(executar=_candidatos)
    acoes = candidatos.add_subparsers(dest="acao", metavar="acao")
    for acao, (_, _, explicacao) in DECISOES.items():
        ajuda = f"{acao.capitalize()}: {explicacao}."
        subparser = acoes.add_parser(acao, help=ajuda, description=ajuda)
        subparser.add_argument(
            "canal_ids", nargs="+", metavar="UC...", help="Um ou mais IDs de canal (UC...)."
        )


def _idioma(texto: str) -> Idioma:
    try:
        return Idioma(texto.strip().lower())
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{texto}' não é um idioma: use pt ou en.") from None


def _configurar_palavras(palavras: argparse.ArgumentParser) -> None:
    palavras.set_defaults(executar=_palavras)
    palavras.add_argument(
        "--idioma",
        dest="filtro_idioma",
        type=_idioma,
        help="Mostra só as palavras desse idioma (pt ou en).",
    )
    acoes = palavras.add_subparsers(dest="acao", metavar="acao")
    for acao, ajuda in {
        "adicionar": "Cadastra uma palavra-chave.",
        "remover": "Tira uma palavra-chave.",
    }.items():
        subparser = acoes.add_parser(acao, help=ajuda, description=ajuda)
        subparser.add_argument("termo", help="Palavra ou expressão, entre aspas se tiver espaço.")
        subparser.add_argument("--idioma", type=_idioma, required=True, help="pt ou en.")
    sugerir = acoes.add_parser(
        "sugerir",
        help="Sugere palavras a partir dos títulos dos outliers e cadastra as que você escolher.",
        description=(
            "Lê os outliers longos da lista de acompanhamento, mostra as palavras que mais se "
            "repetem nos títulos e pergunta quais cadastrar."
        ),
    )
    sugerir.add_argument(
        "--minimo-titulos",
        type=_inteiro_positivo,
        default=2,
        help="Só sugere palavras que aparecem em pelo menos tantos títulos (padrão: 2).",
    )
    sugerir.add_argument(
        "--maximo",
        type=_inteiro_positivo,
        default=10,
        help="Quantas sugestões mostrar, no máximo (padrão: 10).",
    )


def executar(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada real: prepara a rede e roda o comando."""
    composicao.confiar_nos_certificados_do_windows()
    return main(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        return args.executar(args)
    except ErroSonda as erro:
        print(erro, file=sys.stderr)
        return 1
    except Exception as erro:
        mensagem = composicao.explicar_erro_de_rede(erro)
        if mensagem is None:
            raise
        print(mensagem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
