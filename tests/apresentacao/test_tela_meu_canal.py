from datetime import UTC, date, datetime, timedelta

from sonda.apresentacao.tela_meu_canal import FiltroDeTipo, montar_tela
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import ResumoAlcance


def _longo() -> VideoDoRelatorio:
    return VideoDoRelatorio(
        "a", "Lovecraft inventou o horror?", timedelta(minutes=13), ResumoAlcance("a", 4657, 75, 75 / 4657),
        DesempenhoVideo("a", 493, 600, 207.0, 26.4, 3, tipo="VIDEO_ON_DEMAND"), None, None,
    )


def _short() -> VideoDoRelatorio:
    return VideoDoRelatorio(
        "s", "Um Short", None, ResumoAlcance("s", 98, 3, 3 / 98),
        DesempenhoVideo("s", 111, 30, 10.0, 38.0, 0, tipo="SHORTS"), None, None,
    )


def _sem_tipo() -> VideoDoRelatorio:
    return VideoDoRelatorio(
        "t", "Tipo desconhecido", None, ResumoAlcance("t", 500, 5, 0.01),
        DesempenhoVideo("t", 20, 5, 30.0, 40.0, 0), None, None,
    )


def _so_alcance() -> VideoDoRelatorio:
    return VideoDoRelatorio("b", "Sem views", None, ResumoAlcance("b", 29, 0, 0.0), None, None, None)


def _relatorio(
    videos: list[VideoDoRelatorio], desempenho_baixado: bool = True, titulos: bool = True,
    inicio: date = date(2026, 11, 7), primeiro: date | None = date(2026, 11, 7),
) -> RelatorioCanal:
    return RelatorioCanal(
        datetime(2026, 12, 6, 10, 42, tzinfo=UTC), inicio, date(2026, 12, 4), videos, titulos,
        desempenho_baixado, primeiro,
    )


def test_linha_de_estado_diz_o_periodo_e_quantos_dias() -> None:
    tela = montar_tela(_relatorio([_longo()]), FiltroDeTipo.TODOS)

    assert tela.estado == "Dados de 07/11/2026 a 04/12/2026 (28 dias)"


def test_cada_video_vira_uma_linha_com_os_numeros_em_portugues() -> None:
    tela = montar_tela(_relatorio([_longo(), _short()]), FiltroDeTipo.TODOS)

    primeira = tela.linhas[0]
    assert primeira.titulo == "Lovecraft inventou o horror?"
    assert (primeira.tipo, primeira.impressoes, primeira.ctr) == ("Longo", "4.657", "1,6%")
    assert (primeira.views, primeira.retencao) == ("493", "26%")
    assert tela.linhas[1].tipo == "Short"


def test_poucos_dados_leva_asterisco_no_ctr_e_explica_com_o_limite() -> None:
    video = VideoDoRelatorio(
        "s", "Um Short", None, ResumoAlcance("s", 98, 3, 3 / 98, limite_poucos_dados=250),
        DesempenhoVideo("s", 111, 30, 10.0, 38.0, 0, tipo="SHORTS"), None, None,
    )

    tela = montar_tela(_relatorio([video]), FiltroDeTipo.TODOS)

    assert tela.linhas[0].ctr == "3,1%*"
    assert "Menos de 250 impressões no período: o CTR ainda diz pouco." in tela.avisos


def test_video_sem_views_mostra_traco_e_fica_so_em_todos() -> None:
    video = _so_alcance()

    todos = montar_tela(_relatorio([video]), FiltroDeTipo.TODOS)
    longos = montar_tela(_relatorio([video]), FiltroDeTipo.LONGOS)

    linha = todos.linhas[0]
    assert (linha.tipo, linha.views, linha.retencao) == ("-", "-", "-")
    assert longos.linhas == []


def test_filtro_mostra_so_um_tipo() -> None:
    relatorio = _relatorio([_longo(), _short(), _sem_tipo()])

    assert [l.titulo for l in montar_tela(relatorio, FiltroDeTipo.LONGOS).linhas] == [
        "Lovecraft inventou o horror?"
    ]
    assert [l.titulo for l in montar_tela(relatorio, FiltroDeTipo.SHORTS).linhas] == ["Um Short"]
    assert len(montar_tela(relatorio, FiltroDeTipo.TODOS).linhas) == 3


def test_filtro_sem_resultado_explica_em_vez_de_mostrar_tabela_vazia() -> None:
    relatorio = _relatorio([_longo()])

    tela = montar_tela(relatorio, FiltroDeTipo.SHORTS)

    assert tela.linhas == []
    assert tela.mensagem_vazia == "Nenhum Short no período."
    assert montar_tela(_relatorio([_short()]), FiltroDeTipo.LONGOS).mensagem_vazia == (
        "Nenhum vídeo longo no período."
    )


def test_sem_nenhum_video_a_mensagem_e_a_do_periodo() -> None:
    tela = montar_tela(_relatorio([]), FiltroDeTipo.TODOS)

    assert tela.mensagem_vazia == "Nenhum vídeo teve impressões ou views nesse período."


def test_com_videos_nao_ha_mensagem_vazia() -> None:
    assert montar_tela(_relatorio([_longo()]), FiltroDeTipo.TODOS).mensagem_vazia is None


def test_avisa_quando_o_desempenho_ainda_nao_foi_baixado() -> None:
    tela = montar_tela(_relatorio([_so_alcance()], desempenho_baixado=False), FiltroDeTipo.TODOS)

    assert "Views, duração e retenção ainda não foram baixadas." in tela.avisos


def test_avisa_historico_curto_de_impressoes_e_titulos_indisponiveis() -> None:
    tela = montar_tela(
        _relatorio([_longo()], titulos=False, inicio=date(2026, 11, 6), primeiro=date(2026, 11, 25)),
        FiltroDeTipo.TODOS,
    )

    assert "Impressões registradas desde 25/11/2026 (10 dias); nos dias anteriores não houve nenhuma." in tela.avisos
    assert "Não consegui buscar os títulos; mostrei o ID de cada vídeo." in tela.avisos


def test_sem_avisos_quando_esta_tudo_certo() -> None:
    assert montar_tela(_relatorio([_longo()]), FiltroDeTipo.TODOS).avisos == []


def test_o_filtro_tem_rotulos_em_portugues() -> None:
    assert [f.value for f in FiltroDeTipo] == ["Todos", "Longos", "Shorts"]


def test_cada_linha_carrega_o_id_do_video_para_abrir_o_detalhe() -> None:
    tela = montar_tela(_relatorio([_longo(), _short(), _so_alcance()]), FiltroDeTipo.TODOS)

    assert [l.video_id for l in tela.linhas] == ["a", "s", "b"]


def test_titulos_dos_videos_servem_a_outras_abas_so_quando_os_titulos_existem() -> None:
    from sonda.apresentacao.tela_meu_canal import titulos_dos_videos

    com = _relatorio([_longo(), _short()])
    sem = _relatorio([_longo()], titulos=False)

    assert titulos_dos_videos(com) == ["Lovecraft inventou o horror?", "Um Short"]
    assert titulos_dos_videos(sem) == []  # sem títulos o que há são IDs, que não servem de termo
    assert titulos_dos_videos(None) == []
