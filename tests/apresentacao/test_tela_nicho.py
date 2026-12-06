from datetime import UTC, datetime

from sonda.apresentacao.tela_meu_canal import FiltroDeTipo
from sonda.apresentacao.tela_nicho import montar_tela_nicho, texto_da_confirmacao
from sonda.dominio.modelos import Canal, Outlier, Video
from sonda.dominio.tipo_video import TipoVideo

CANAIS = [Canal("UC1", "Canal Um"), Canal("UC2", "Canal Dois")]


def _outlier(id_: str, razao: float, tipo: TipoVideo = TipoVideo.LONGO, views: int = 12345) -> Outlier:
    video = Video(id_, "UC1", views, datetime(2026, 3, 5, tzinfo=UTC), tipo, f"Título {id_}", "Canal Um")
    return Outlier(video, razao)


def test_lista_vazia_manda_adicionar_canais_pela_descoberta() -> None:
    tela = montar_tela_nicho([], None, FiltroDeTipo.TODOS)

    assert tela.resumo_da_lista == "A lista de acompanhamento está vazia."
    assert tela.canais == []
    assert tela.mensagem_vazia is None and tela.linhas == []


def test_resumo_da_lista_conta_os_canais() -> None:
    um = montar_tela_nicho(CANAIS[:1], None, FiltroDeTipo.TODOS)
    dois = montar_tela_nicho(CANAIS, None, FiltroDeTipo.TODOS)

    assert um.resumo_da_lista == "1 canal na lista de acompanhamento."
    assert dois.resumo_da_lista == "2 canais na lista de acompanhamento."
    assert [(c.id, c.nome) for c in dois.canais] == [("UC1", "Canal Um"), ("UC2", "Canal Dois")]


def test_antes_de_calcular_os_outliers_a_tela_manda_clicar_no_botao() -> None:
    tela = montar_tela_nicho(CANAIS, None, FiltroDeTipo.TODOS)

    assert tela.linhas == []
    assert tela.mensagem_vazia == "Os outliers ainda não foram calculados. Clique em Ver outliers."


def test_cada_outlier_vira_uma_linha_em_portugues() -> None:
    tela = montar_tela_nicho(CANAIS, [_outlier("a", 6.14), _outlier("s", 3.0, TipoVideo.SHORT, 99)], FiltroDeTipo.TODOS)

    primeira, segunda = tela.linhas
    assert (primeira.video_id, primeira.razao, primeira.tipo) == ("a", "6,1x", "Longo")
    assert (primeira.views, primeira.data, primeira.canal, primeira.titulo) == (
        "12.345", "05/03/2026", "Canal Um", "Título a",
    )
    assert (segunda.razao, segunda.tipo, segunda.views) == ("3,0x", "Short", "99")
    assert tela.mensagem_vazia is None


def test_filtro_separa_longos_e_shorts_e_explica_quando_nao_sobra_nada() -> None:
    outliers = [_outlier("a", 6.0), _outlier("s", 3.0, TipoVideo.SHORT)]

    longos = montar_tela_nicho(CANAIS, outliers, FiltroDeTipo.LONGOS)
    shorts = montar_tela_nicho(CANAIS, outliers[:1], FiltroDeTipo.SHORTS)

    assert [l.video_id for l in longos.linhas] == ["a"]
    assert shorts.linhas == [] and shorts.mensagem_vazia == "Nenhum outlier Short."


def test_calculado_sem_nenhum_outlier_diz_isso() -> None:
    tela = montar_tela_nicho(CANAIS, [], FiltroDeTipo.TODOS)

    assert tela.mensagem_vazia == "Nenhum outlier encontrado nos canais da lista."


def test_confirmacao_diz_o_custo_estimado_e_que_nao_toca_na_busca() -> None:
    texto = texto_da_confirmacao(64)

    assert "64 canais" in texto and "cerca de 576 unidades" in texto
    assert "10.000" in texto and "cota de busca" in texto
    assert "1 canal" in texto_da_confirmacao(1)


def test_cartoes_do_nicho_contam_canais_e_outliers() -> None:
    antes = montar_tela_nicho(CANAIS, None, FiltroDeTipo.TODOS)
    depois = montar_tela_nicho(CANAIS, [_outlier("a", 5.0), _outlier("b", 3.0, TipoVideo.SHORT)], FiltroDeTipo.LONGOS)

    assert [(c.rotulo, c.valor) for c in antes.cartoes] == [("Canais na lista", "2"), ("Outliers achados", "-")]
    # o cartão conta o que foi achado, não o que o filtro mostra
    assert [(c.rotulo, c.valor) for c in depois.cartoes] == [("Canais na lista", "2"), ("Outliers achados", "2")]


def test_cartao_de_outliers_sem_nenhum_achado_mostra_zero() -> None:
    tela = montar_tela_nicho(CANAIS, [], FiltroDeTipo.TODOS)

    assert tela.cartoes[1].valor == "0"


def test_linha_de_outlier_traz_o_codigo_do_tipo() -> None:
    tela = montar_tela_nicho(CANAIS, [_outlier("a", 5.0), _outlier("b", 3.0, TipoVideo.SHORT)], FiltroDeTipo.TODOS)

    assert [l.tipo_codigo for l in tela.linhas] == ["longo", "short"]


def test_o_cartao_de_outliers_mostra_quando_foi_lida_a_leitura() -> None:
    lida_em = datetime(2026, 12, 6, 14, 2).astimezone()
    tela = montar_tela_nicho(CANAIS, [_outlier("a", 6.0)], FiltroDeTipo.TODOS, lida_em, ["UC1", "UC2"])

    cartao = tela.cartoes[1]
    assert (cartao.rotulo, cartao.valor, cartao.apoio) == ("Outliers achados", "1", "lido em 06/12/2026, 14:02")
    assert tela.nota_da_lista is None


def test_sem_leitura_o_cartao_nao_inventa_data() -> None:
    cartao = montar_tela_nicho(CANAIS, None, FiltroDeTipo.TODOS).cartoes[1]

    assert (cartao.valor, cartao.apoio) == ("-", "ainda não lido")


def test_avisa_quando_a_lista_mudou_depois_da_leitura() -> None:
    lida_em = datetime(2026, 12, 6, 14, 2).astimezone()

    entrou = montar_tela_nicho(CANAIS, [], FiltroDeTipo.TODOS, lida_em, ["UC1"])
    saiu = montar_tela_nicho(CANAIS[:1], [], FiltroDeTipo.TODOS, lida_em, ["UC1", "UC2"])
    trocou = montar_tela_nicho(CANAIS, [], FiltroDeTipo.TODOS, lida_em, ["UC1", "UC9"])
    igual = montar_tela_nicho(CANAIS, [], FiltroDeTipo.TODOS, lida_em, ["UC2", "UC1"])

    aviso = "A lista mudou depois desta leitura; leia de novo para incluir as mudanças."
    assert entrou.nota_da_lista == saiu.nota_da_lista == trocou.nota_da_lista == aviso
    assert igual.nota_da_lista is None


def test_sem_leitura_nao_ha_nota_de_lista_mudada() -> None:
    assert montar_tela_nicho(CANAIS, None, FiltroDeTipo.TODOS, None, None).nota_da_lista is None
