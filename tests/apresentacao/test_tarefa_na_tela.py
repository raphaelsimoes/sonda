from datetime import date

import pytest

from sonda.aplicacao.atualizar_canal import Falha, ResultadoAtualizacao
from sonda.aplicacao.baixar_alcance import ResultadoDownload
from sonda.aplicacao.baixar_desempenho import ResultadoDesempenho
from sonda.aplicacao.completar_canal import ResultadoCompletar
from sonda.apresentacao.tarefa_na_tela import (
    TEXTO_DA_CONFIRMACAO,
    Desfecho,
    SituacaoDaTarefa,
    desfecho_da_atualizacao,
    desfecho_do_tentar_de_novo,
    executar_tarefa,
)
from sonda.dominio.erros import ErroSonda


def _resultado(
    dias_novos: int = 3, ja: int = 25, videos: int = 5, retencoes: int = 5, fontes: int = 5,
    fora: int = 0, falhas: list[Falha] | None = None,
) -> ResultadoAtualizacao:
    return ResultadoAtualizacao(
        ResultadoDownload(dias_novos, ja, 100),
        ResultadoDesempenho(date(2026, 11, 7), date(2026, 12, 4), 8),
        videos, fora, retencoes, fontes, falhas or [],
    )


# --- resumo da atualização --------------------------------------------------


def test_resumo_da_atualizacao_conta_alcance_desempenho_retencao_e_fontes() -> None:
    desfecho = desfecho_da_atualizacao(_resultado(dias_novos=3, ja=25))

    assert desfecho.resumo == [
        "Alcance: 3 dias novos; 25 já estavam guardados.",
        "Desempenho: 8 vídeos de 07/11/2026 a 04/12/2026.",
        "Retenção: 5 de 5 vídeos.",
        "Fontes de tráfego: 5 de 5 vídeos.",
    ]
    assert desfecho.falhas == []


def test_resumo_no_singular_e_sem_dia_novo() -> None:
    desfecho = desfecho_da_atualizacao(_resultado(dias_novos=0, ja=1))

    assert desfecho.resumo[0] == "Alcance: nenhum dia novo (1 já guardado)."
    um = desfecho_da_atualizacao(_resultado(dias_novos=1, ja=1))
    assert um.resumo[0] == "Alcance: 1 dia novo; 1 já estava guardado."


def test_resumo_sem_videos_com_views_explica_por_que_nao_baixou_retencao() -> None:
    desfecho = desfecho_da_atualizacao(_resultado(videos=0, retencoes=0, fontes=0))

    assert "Nenhum vídeo teve views no período: retenção e fontes de tráfego não foram baixadas." in desfecho.resumo
    assert not any(l.startswith("Retenção") for l in desfecho.resumo)


def test_resumo_avisa_dos_videos_fora_do_limite() -> None:
    desfecho = desfecho_da_atualizacao(_resultado(fora=4))

    assert "Só os 10 mais vistos entram na retenção e nas fontes; 4 ficaram de fora." in desfecho.resumo


def test_falhas_agrupadas_por_mensagem_com_etapa_e_video() -> None:
    falhas = [
        Falha("retenção", "a", "Erro 500"),
        Falha("fontes de tráfego", "a", "Erro 500"),
        Falha("retenção", "b", "Erro 403"),
    ]

    desfecho = desfecho_da_atualizacao(_resultado(falhas=falhas))

    assert desfecho.falhas == [
        "Erro 500 (fontes de tráfego de a, retenção de a)",
        "Erro 403 (retenção de b)",
    ]


# --- resumo do "tentar de novo" ---------------------------------------------


def _completar(videos: int = 2, ja: int = 3, retencoes: int = 2, fontes: int = 1,
               fora: int = 0, falhas: list[Falha] | None = None) -> ResultadoCompletar:
    return ResultadoCompletar(videos, ja, fora, retencoes, fontes, falhas or [])


def test_tentar_de_novo_sem_nada_a_baixar_diz_isso() -> None:
    desfecho = desfecho_do_tentar_de_novo(_completar(videos=0, ja=5, retencoes=0, fontes=0))

    assert desfecho.resumo == ["Nada a baixar: os 5 vídeos mais vistos já tinham retenção e fontes."]


def test_tentar_de_novo_conta_o_que_baixou_e_o_que_ja_estava_completo() -> None:
    desfecho = desfecho_do_tentar_de_novo(_completar(retencoes=1, fontes=2, ja=1))

    assert desfecho.resumo == [
        "Retenção: 1 baixada.",
        "Fontes de tráfego: 2 baixadas.",
        "1 já estava completo.",
    ]


def test_tentar_de_novo_com_falhas_devolve_as_falhas() -> None:
    desfecho = desfecho_do_tentar_de_novo(_completar(falhas=[Falha("retenção", "a", "Erro 500")]))

    assert desfecho.falhas == ["Erro 500 (retenção de a)"]


# --- executar a tarefa -------------------------------------------------------


def test_executa_registra_o_andamento_o_resumo_e_libera_o_botao() -> None:
    situacao = SituacaoDaTarefa()
    estados: list[bool] = []

    def tarefa(progresso) -> Desfecho:
        estados.append(situacao.rodando)
        progresso("Baixando impressões e CTR (só os dias novos)...")
        progresso("  1/5 abc")
        return Desfecho(["Pronto."], ["Erro 500 (retenção de a)"])

    executar_tarefa(tarefa, situacao)

    assert estados == [True]  # durante a tarefa o botão fica desligado
    assert situacao.rodando is False
    assert situacao.andamento == ["Baixando impressões e CTR (só os dias novos)...", "1/5 abc"]
    assert situacao.resumo == ["Pronto."]
    assert situacao.falhas == ["Erro 500 (retenção de a)"]
    assert situacao.pode_tentar_de_novo is True
    assert situacao.erro is None and situacao.precisa_de_login is False


def test_nova_execucao_limpa_o_resultado_anterior() -> None:
    situacao = SituacaoDaTarefa(resumo=["velho"], falhas=["velha"], erro="velho", andamento=["velho"])

    executar_tarefa(lambda progresso: Desfecho(["novo"], []), situacao)

    assert (situacao.resumo, situacao.falhas, situacao.erro, situacao.andamento) == (["novo"], [], None, [])
    assert situacao.pode_tentar_de_novo is False


def test_nao_roda_duas_vezes_ao_mesmo_tempo() -> None:
    situacao = SituacaoDaTarefa(rodando=True)
    chamadas: list[int] = []

    executar_tarefa(lambda progresso: chamadas.append(1) or Desfecho([], []), situacao)

    assert chamadas == []
    assert situacao.rodando is True


def test_erro_do_sonda_vira_mensagem_sem_traceback_e_libera_o_botao() -> None:
    situacao = SituacaoDaTarefa()

    def tarefa(progresso) -> Desfecho:
        raise ErroSonda("Ainda não há job de alcance.")

    executar_tarefa(tarefa, situacao)

    assert situacao.erro == "Ainda não há job de alcance."
    assert situacao.rodando is False
    assert situacao.precisa_de_login is False


def test_login_vencido_pede_o_botao_entrar_de_novo(monkeypatch: pytest.MonkeyPatch) -> None:
    situacao = SituacaoDaTarefa()
    monkeypatch.setattr("sonda.composicao.precisa_refazer_login", lambda erro: True)

    def tarefa(progresso) -> Desfecho:
        raise ErroSonda("O login venceu.")

    executar_tarefa(tarefa, situacao)

    assert situacao.erro == "O login do canal venceu ou ainda não foi feito. Clique em Entrar de novo."
    assert situacao.precisa_de_login is True


def test_erro_de_rede_vira_mensagem_em_portugues(monkeypatch: pytest.MonkeyPatch) -> None:
    situacao = SituacaoDaTarefa()
    monkeypatch.setattr("sonda.composicao.explicar_erro_de_rede", lambda erro: "Sem rede.")

    def tarefa(progresso) -> Desfecho:
        raise OSError("falhou")

    executar_tarefa(tarefa, situacao)

    assert situacao.erro == "Sem rede."
    assert situacao.rodando is False


def test_erro_inesperado_nao_derruba_a_janela(monkeypatch: pytest.MonkeyPatch) -> None:
    situacao = SituacaoDaTarefa()
    monkeypatch.setattr("sonda.composicao.explicar_erro_de_rede", lambda erro: None)

    def tarefa(progresso) -> Desfecho:
        raise KeyError("x")

    executar_tarefa(tarefa, situacao)

    assert situacao.erro is not None and "KeyError" in situacao.erro
    assert situacao.rodando is False


def test_a_confirmacao_diz_o_custo_antes_de_gastar() -> None:
    assert "Analytics API" in TEXTO_DA_CONFIRMACAO
    assert "cota" in TEXTO_DA_CONFIRMACAO
    assert "busca" in TEXTO_DA_CONFIRMACAO  # não toca na cota de busca


# --- resumo do relatório -----------------------------------------------------


def _relatorio_gerado(videos: int = 8, pendencias: int = 0):
    from pathlib import Path

    from sonda.aplicacao.gerar_relatorio_canal import ResultadoRelatorioCanal

    pasta = Path("C:/sonda/relatorios")
    return ResultadoRelatorioCanal(
        [pasta / "2026-12-06_1042_canal.md", pasta / "2026-12-06_1042_canal.csv"], videos, pendencias
    )


def test_desfecho_do_relatorio_diz_quantos_videos_e_quais_arquivos() -> None:
    from pathlib import Path

    from sonda.apresentacao.tarefa_na_tela import desfecho_do_relatorio

    desfecho = desfecho_do_relatorio(_relatorio_gerado())

    assert desfecho.resumo == [
        "Relatório do canal gerado (8 vídeos).",
        "2026-12-06_1042_canal.md",
        "2026-12-06_1042_canal.csv",
    ]
    assert desfecho.pasta == Path("C:/sonda/relatorios")
    assert desfecho.falhas == []


def test_desfecho_do_relatorio_no_singular() -> None:
    from sonda.apresentacao.tarefa_na_tela import desfecho_do_relatorio

    assert desfecho_do_relatorio(_relatorio_gerado(videos=1)).resumo[0] == "Relatório do canal gerado (1 vídeo)."


def test_desfecho_do_relatorio_avisa_do_que_falta_e_aponta_os_botoes() -> None:
    from sonda.apresentacao.tarefa_na_tela import desfecho_do_relatorio

    um = desfecho_do_relatorio(_relatorio_gerado(pendencias=1)).resumo[-1]
    varios = desfecho_do_relatorio(_relatorio_gerado(pendencias=6)).resumo[-1]

    assert um == "Falta 1 dado no relatório (retenção, fontes ou desempenho ainda não baixados). Use Atualizar ou Tentar de novo."
    assert varios.startswith("Faltam 6 dados no relatório")


def test_a_situacao_guarda_a_pasta_do_relatorio_e_limpa_na_proxima_execucao() -> None:
    from pathlib import Path

    situacao = SituacaoDaTarefa()

    executar_tarefa(lambda progresso: Desfecho(["ok"], [], Path("C:/x")), situacao)
    assert situacao.pasta == Path("C:/x")

    executar_tarefa(lambda progresso: Desfecho(["ok"], []), situacao)
    assert situacao.pasta is None


# --- erros traduzidos para a tela (nada de terminal) ----------------------------


def _erro_da_tarefa(erro: Exception) -> str | None:
    situacao = SituacaoDaTarefa()

    def tarefa(progresso) -> Desfecho:
        raise erro

    executar_tarefa(tarefa, situacao)
    return situacao.erro


def test_job_de_alcance_ausente_manda_para_a_configuracao_e_nao_para_o_terminal() -> None:
    from sonda.aplicacao.consultar_relatorios_alcance import SemJobDeAlcance

    texto = _erro_da_tarefa(SemJobDeAlcance("Ainda não há job. Rode: poetry run python -m sonda canal ativar-ctr"))

    assert "Configuração" in texto and "Ativar impressões e CTR" in texto
    assert "poetry" not in texto


def test_chave_ausente_manda_para_a_configuracao(monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda import composicao

    monkeypatch.setattr(composicao, "erro_de_configuracao", lambda erro: "chave")

    texto = _erro_da_tarefa(ErroSonda("Chave não encontrada em C:/pasta/chave.txt"))

    assert "Configuração" in texto and "chave" in texto.lower()
    assert "C:/" not in texto


def test_client_ausente_manda_para_a_configuracao(monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda import composicao

    monkeypatch.setattr(composicao, "erro_de_configuracao", lambda erro: "cliente")

    texto = _erro_da_tarefa(ErroSonda("Não achei o client em C:/pasta"))

    assert "Configuração" in texto and "client" in texto.lower()
    assert "C:/" not in texto


def test_login_vencido_diz_para_clicar_em_entrar_de_novo(monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda import composicao

    monkeypatch.setattr(composicao, "precisa_refazer_login", lambda erro: True)

    texto = _erro_da_tarefa(ErroSonda("O login venceu. Para refazer, rode: poetry run python -m sonda configurar login"))

    assert texto == "O login do canal venceu ou ainda não foi feito. Clique em Entrar de novo."
