from datetime import UTC, date, datetime, timedelta

from sonda.apresentacao.detalhe_do_video import montar_detalhe
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import ResumoAlcance
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao

CURVA = CurvaDeRetencao(
    "a",
    [PontoDeRetencao(0.01, 1.0, 0.5), PontoDeRetencao(0.5, 0.5, 0.6), PontoDeRetencao(1.0, 0.2, None)],
)
TRAFEGO = TrafegoDoVideo(
    "a", [FonteDeTrafego("YT_SEARCH", 300, 1200), FonteDeTrafego("RELATED_VIDEO", 100, 480)]
)


def _completo(tipo: str = "VIDEO_ON_DEMAND") -> VideoDoRelatorio:
    return VideoDoRelatorio(
        "a", "Lovecraft | o horror?", timedelta(minutes=13), ResumoAlcance("a", 4123, 88, 88 / 4123),
        DesempenhoVideo("a", 1234, 600, 125.0, 43.4, 7, tipo=tipo), CURVA, TRAFEGO,
    )


def _sem_downloads(video_id: str = "c", views: int = 50) -> VideoDoRelatorio:
    return VideoDoRelatorio(
        video_id, f"Vídeo {video_id}", None, ResumoAlcance(video_id, 500, 5, 0.01),
        DesempenhoVideo(video_id, views, 20, 30.0, 40.0, 1, tipo="VIDEO_ON_DEMAND"), None, None,
    )


def _sem_views() -> VideoDoRelatorio:
    return VideoDoRelatorio("b", "Sem views", None, ResumoAlcance("b", 40, 1, 0.025), None, None, None)


def _relatorio(videos: list[VideoDoRelatorio], desempenho_baixado: bool = True) -> RelatorioCanal:
    return RelatorioCanal(
        datetime(2026, 12, 6, 10, 42, tzinfo=UTC), date(2026, 11, 7), date(2026, 12, 4), videos, True,
        desempenho_baixado, date(2026, 11, 7),
    )


def test_cabecalho_com_titulo_tipo_duracao_e_endereco() -> None:
    detalhe = montar_detalhe(_relatorio([_completo()]), "a")

    assert detalhe is not None
    assert detalhe.titulo == "Lovecraft | o horror?"
    assert detalhe.subtitulo == "Longo · 13:00 · https://youtu.be/a"


def test_cabecalho_sem_tipo_nem_duracao_mostra_so_o_endereco() -> None:
    detalhe = montar_detalhe(_relatorio([_sem_views()]), "b")

    assert detalhe is not None
    assert detalhe.subtitulo == "https://youtu.be/b"


def test_numeros_do_funil_em_portugues_com_asterisco_de_poucos_dados() -> None:
    detalhe = montar_detalhe(_relatorio([_completo()]), "a")

    assert detalhe is not None
    assert detalhe.numeros == [
        ("Impressões", "4.123"), ("CTR", "2,1%"), ("Views", "1.234"),
        ("Duração média", "2:05"), ("Retenção média", "43%"), ("Inscritos", "7"),
    ]
    pouco = montar_detalhe(_relatorio([_sem_views()]), "b")
    assert pouco is not None
    assert ("CTR", "2,5%*") in pouco.numeros
    assert ("Views", "-") in pouco.numeros


def test_retencao_nos_momentos_do_video_com_barra_e_comparacao() -> None:
    detalhe = montar_detalhe(_relatorio([_completo()]), "a")

    assert detalhe is not None
    assert [l.momento for l in detalhe.retencao] == [
        "0:15", "0:30", "1:00", "1:30", "Meio (6:30)", "Fim (13:00)",
    ]
    quinze, *_, meio, fim = detalhe.retencao
    assert quinze.audiencia == "99%" and 0.98 < quinze.fracao < 1.0
    assert (meio.audiencia, meio.relativo, meio.fracao) == ("50%", "60", 0.5)
    assert (fim.audiencia, fim.relativo) == ("20%", "-")  # o último ponto não tem comparação


def test_maior_queda_diz_o_trecho_e_os_pontos_de_audiencia() -> None:
    detalhe = montar_detalhe(_relatorio([_completo()]), "a")

    assert detalhe is not None
    assert detalhe.maior_queda == "Maior queda: entre 0:08 e 6:30 (50 pontos de audiência)."


def test_fontes_de_trafego_com_parte_das_views_e_barra() -> None:
    detalhe = montar_detalhe(_relatorio([_completo()]), "a")

    assert detalhe is not None
    busca, relacionados = detalhe.fontes
    assert (busca.fonte, busca.views, busca.parte, busca.minutos) == ("Busca do YouTube", "300", "75,0%", "1.200")
    assert busca.fracao == 0.75 and relacionados.parte == "25,0%"


def test_short_leva_o_aviso_de_que_nao_se_compara_com_longo() -> None:
    short = montar_detalhe(_relatorio([_completo("SHORTS")]), "a")
    longo = montar_detalhe(_relatorio([_completo()]), "a")

    assert short is not None and longo is not None
    assert short.aviso_do_tipo is not None and "não compare" in short.aviso_do_tipo
    assert longo.aviso_do_tipo is None


def test_sem_retencao_nem_fontes_baixadas_manda_atualizar_ou_tentar_de_novo() -> None:
    detalhe = montar_detalhe(_relatorio([_sem_downloads()]), "c")

    assert detalhe is not None
    assert detalhe.retencao == [] and detalhe.fontes == []
    esperado = "ainda não foi baixada. Use Atualizar ou Tentar de novo."
    assert detalhe.aviso_da_retencao is not None and esperado in detalhe.aviso_da_retencao
    assert detalhe.aviso_das_fontes is not None and "fontes de tráfego" in detalhe.aviso_das_fontes


def test_video_sem_views_explica_que_nao_ha_o_que_baixar() -> None:
    detalhe = montar_detalhe(_relatorio([_sem_views()]), "b")

    assert detalhe is not None
    for aviso in (detalhe.aviso_da_retencao, detalhe.aviso_das_fontes):
        assert aviso is not None and "sem views" in aviso and "Atualizar" not in aviso


def test_video_fora_dos_dez_mais_vistos_explica_o_limite() -> None:
    videos = [_sem_downloads(f"v{i}", views=100 - i) for i in range(11)]

    detalhe = montar_detalhe(_relatorio(videos), "v10")

    assert detalhe is not None
    assert detalhe.aviso_da_retencao is not None and "10 mais vistos" in detalhe.aviso_da_retencao
    assert "Atualizar" not in detalhe.aviso_da_retencao


def test_dentro_dos_dez_mais_vistos_ainda_manda_atualizar() -> None:
    videos = [_sem_downloads(f"v{i}", views=100 - i) for i in range(11)]

    detalhe = montar_detalhe(_relatorio(videos), "v9")

    assert detalhe is not None
    assert detalhe.aviso_da_retencao is not None and "Atualizar" in detalhe.aviso_da_retencao


def test_curva_ou_fontes_sem_pontos_dizem_que_o_youtube_nao_devolveu() -> None:
    vazio = VideoDoRelatorio(
        "a", "A", None, None, DesempenhoVideo("a", 10, 1, 5.0, 5.0, 0),
        CurvaDeRetencao("a", []), TrafegoDoVideo("a", []),
    )

    detalhe = montar_detalhe(_relatorio([vazio]), "a")

    assert detalhe is not None
    assert detalhe.aviso_da_retencao == "O YouTube não devolveu pontos de retenção para este vídeo."
    assert detalhe.aviso_das_fontes == "O YouTube não devolveu fontes de tráfego para este vídeo."


def test_sem_duracao_os_momentos_saem_em_porcentagem_do_video() -> None:
    video = VideoDoRelatorio("a", "A", None, None, None, CURVA, None)

    detalhe = montar_detalhe(_relatorio([video], desempenho_baixado=False), "a")

    assert detalhe is not None
    assert detalhe.retencao[0].momento == "5% do vídeo"


def test_video_desconhecido_devolve_nada() -> None:
    assert montar_detalhe(_relatorio([_completo()]), "nao-existe") is None
