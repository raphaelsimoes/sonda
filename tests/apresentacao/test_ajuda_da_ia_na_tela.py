from datetime import UTC, date, datetime, timedelta

from sonda.apresentacao.ajuda_da_ia_na_tela import (
    LIMITE_DE_CARACTERES,
    NOTA_DA_AJUDA,
    SITES_DE_IA,
    abrir_site_da_ia,
    salvar_da_tela,
    TEXTO_COPIADO,
    TEXTO_COPIA_FALHOU,
    OUTLIERS_MAXIMO,
    OUTLIERS_PADRAO,
    PERGUNTAS_PRONTAS,
    Bloco,
    DadosDaIA,
    PedidoDaIA,
    montar_pacote,
    nome_do_arquivo,
    normalizar_quantos_outliers,
    opcoes_dos_blocos,
    javascript_para_copiar,
    javascript_para_selecionar,
    pedido_padrao,
    texto_da_contagem,
    texto_do_tamanho,
)
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.modelos import Outlier, Video
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import ResumoAlcance
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao
from sonda.dominio.tipo_video import TipoVideo

CURVA = CurvaDeRetencao(
    "a", [PontoDeRetencao(0.01, 1.0, 0.5), PontoDeRetencao(0.5, 0.5, 0.6), PontoDeRetencao(1.0, 0.2, None)]
)
TRAFEGO = TrafegoDoVideo("a", [FonteDeTrafego("YT_SEARCH", 300, 1200), FonteDeTrafego("RELATED_VIDEO", 100, 480)])


def _completo(id_: str = "a", titulo: str = "Lovecraft | o horror?") -> VideoDoRelatorio:
    return VideoDoRelatorio(
        id_, titulo, timedelta(minutes=13), ResumoAlcance(id_, 4123, 88, 88 / 4123),
        DesempenhoVideo(id_, 1234, 600, 125.0, 43.4, 7, tipo="VIDEO_ON_DEMAND"), CURVA, TRAFEGO,
    )


def _so_funil(id_: str = "b") -> VideoDoRelatorio:
    return VideoDoRelatorio(
        id_, "Sem retenção", None, ResumoAlcance(id_, 40, 1, 0.025),
        DesempenhoVideo(id_, 50, 10, 30.0, 35.0, 0, tipo="SHORTS"), None, None,
    )


def _relatorio(videos: list[VideoDoRelatorio]) -> RelatorioCanal:
    return RelatorioCanal(
        datetime(2026, 12, 6, 10, 42, tzinfo=UTC), date(2026, 11, 7), date(2026, 12, 4), videos, True, True,
        date(2026, 11, 7),
    )


def _outlier(i: int, razao: float, tipo: TipoVideo = TipoVideo.LONGO) -> Outlier:
    video = Video(f"o{i}", "UC1", 10_000 + i, datetime(2026, 3, 5, tzinfo=UTC), tipo, f"Título {i}", "Canal Um")
    return Outlier(video, razao)


PALAVRAS = [Palavra("horror cósmico", Idioma.PT), Palavra("cosmic horror", Idioma.EN), Palavra("lovecraft", Idioma.PT)]


def _dados(completo: bool = True) -> DadosDaIA:
    if not completo:
        return DadosDaIA(None, None, [])
    return DadosDaIA(
        _relatorio([_completo(), _so_funil()]), [_outlier(i, 50.0 - i) for i in range(40)], PALAVRAS
    )


def _opcao(dados: DadosDaIA, bloco: Bloco, quantos: int = OUTLIERS_PADRAO):
    return next(o for o in opcoes_dos_blocos(dados, quantos) if o.bloco is bloco)


# --- perguntas e pedido ------------------------------------------------------


def test_as_quatro_perguntas_prontas() -> None:
    assert PERGUNTAS_PRONTAS == (
        "Qual formato devo priorizar no meu próximo vídeo?",
        "Onde estou perdendo audiência nos meus vídeos?",
        "O que posso melhorar nos títulos e nas miniaturas?",
        "Quais outliers do nicho vale a pena adaptar ao meu canal?",
    )


def test_pedido_padrao_marca_tudo_o_que_tem_dado() -> None:
    pedido = pedido_padrao(_dados(), PERGUNTAS_PRONTAS[0])

    assert pedido.pergunta == PERGUNTAS_PRONTAS[0]
    assert pedido.blocos == frozenset(Bloco)
    assert pedido.quantos_outliers == OUTLIERS_PADRAO


def test_pedido_padrao_sem_dados_marca_so_as_regras_de_cautela() -> None:
    pedido = pedido_padrao(_dados(completo=False), PERGUNTAS_PRONTAS[0])

    assert pedido.blocos == frozenset({Bloco.CAUTELA})


# --- blocos: disponibilidade e tamanho ----------------------------------------


def test_com_todos_os_dados_todos_os_blocos_estao_disponiveis_com_tamanho() -> None:
    opcoes = opcoes_dos_blocos(_dados(), OUTLIERS_PADRAO)

    assert [o.bloco for o in opcoes] == [Bloco.FUNIL, Bloco.RETENCAO, Bloco.OUTLIERS, Bloco.PALAVRAS, Bloco.CAUTELA]
    assert all(o.disponivel and o.motivo is None and o.tamanho > 0 for o in opcoes)


def test_sem_dados_do_canal_funil_e_retencao_ficam_desabilitados_com_o_aviso() -> None:
    funil = _opcao(_dados(completo=False), Bloco.FUNIL)
    retencao = _opcao(_dados(completo=False), Bloco.RETENCAO)

    for opcao in (funil, retencao):
        assert not opcao.disponivel and opcao.tamanho == 0
        assert opcao.motivo == "Ainda não há dados do canal. Use Atualizar em Meu canal."


def test_relatorio_sem_videos_conta_como_sem_dados_do_canal() -> None:
    dados = DadosDaIA(_relatorio([]), None, [])

    assert not _opcao(dados, Bloco.FUNIL).disponivel


def test_retencao_so_com_video_que_tem_retencao_ou_fontes_baixadas() -> None:
    dados = DadosDaIA(_relatorio([_so_funil()]), None, [])

    retencao = _opcao(dados, Bloco.RETENCAO)

    assert _opcao(dados, Bloco.FUNIL).disponivel
    assert not retencao.disponivel
    assert retencao.motivo == "Nenhum vídeo tem retenção nem fontes baixadas. Use Atualizar em Meu canal."


def test_outliers_nao_lidos_ficam_desabilitados_e_explicam_que_gasta_cota() -> None:
    dados = DadosDaIA(_relatorio([_completo()]), None, PALAVRAS)

    opcao = _opcao(dados, Bloco.OUTLIERS)

    assert not opcao.disponivel
    assert opcao.motivo == "Leia os outliers no Nicho antes (isso gasta cota, por isso o app não faz sozinho)."


def test_outliers_lidos_mas_vazios_explicam_que_nao_ha_o_que_incluir() -> None:
    opcao = _opcao(DadosDaIA(None, [], []), Bloco.OUTLIERS)

    assert not opcao.disponivel and opcao.motivo == "Nenhum outlier encontrado nos canais da lista."


def test_sem_palavras_o_bloco_de_palavras_fica_desabilitado() -> None:
    opcao = _opcao(DadosDaIA(None, None, []), Bloco.PALAVRAS)

    assert not opcao.disponivel and opcao.motivo == "Nenhuma palavra cadastrada."


def test_regras_de_cautela_estao_sempre_disponiveis() -> None:
    assert _opcao(_dados(completo=False), Bloco.CAUTELA).disponivel


def test_o_tamanho_do_bloco_de_outliers_cresce_com_o_n() -> None:
    pequeno = _opcao(_dados(), Bloco.OUTLIERS, 5).tamanho
    grande = _opcao(_dados(), Bloco.OUTLIERS, 30).tamanho

    assert 0 < pequeno < grande


def test_o_tamanho_de_cada_bloco_bate_com_o_texto_dele_no_pacote() -> None:
    dados = _dados()
    for opcao in opcoes_dos_blocos(dados, 10):
        pedido = PedidoDaIA("p", frozenset({opcao.bloco}), 10)
        sozinho = montar_pacote(dados, pedido).caracteres
        vazio = montar_pacote(dados, PedidoDaIA("p", frozenset(), 10)).caracteres
        assert abs((sozinho - vazio) - opcao.tamanho) <= 2, opcao.bloco  # separadores de linha


def test_texto_do_tamanho_em_portugues() -> None:
    assert texto_do_tamanho(0) == "0 caracteres"
    assert texto_do_tamanho(850) == "850 caracteres"
    assert texto_do_tamanho(1234) == "1.234 caracteres"


# --- outliers: N ------------------------------------------------------------


def test_n_de_outliers_padrao_30_minimo_1_maximo_100() -> None:
    assert (OUTLIERS_PADRAO, OUTLIERS_MAXIMO) == (30, 100)
    assert normalizar_quantos_outliers(None) == 30
    assert normalizar_quantos_outliers(0) == 1
    assert normalizar_quantos_outliers(-5) == 1
    assert normalizar_quantos_outliers(250) == 100
    assert normalizar_quantos_outliers(12.0) == 12
    assert normalizar_quantos_outliers(12.7) == 12


# --- o texto do pacote -----------------------------------------------------------


def test_o_pacote_comeca_com_o_pedido_e_traz_a_pergunta() -> None:
    pacote = montar_pacote(_dados(), pedido_padrao(_dados(), PERGUNTAS_PRONTAS[1]))

    assert pacote.texto.startswith("# Pedido\n\n" + PERGUNTAS_PRONTAS[1])


def test_pergunta_em_branco_vira_pedido_generico() -> None:
    pacote = montar_pacote(_dados(), PedidoDaIA("   ", frozenset({Bloco.CAUTELA}), 30))

    assert "Sem pergunta específica" in pacote.texto


def test_regras_de_cautela_dizem_o_essencial_e_nao_citam_lovecraft() -> None:
    texto = montar_pacote(_dados(), PedidoDaIA("?", frozenset({Bloco.CAUTELA}), 30)).texto

    assert "## Regras de cautela" in texto
    assert "poucas impressões (*)" in texto and "CTR pouco confiável" in texto
    assert "Short e vídeo longo não se comparam" in texto
    assert "só assistente" in texto and "não escreve o texto final" in texto
    assert "ainda não dá para concluir" in texto
    assert "lovecraft" not in texto.lower()  # o app é genérico: nada do nicho no texto fixo


def test_funil_traz_periodo_tipo_e_o_asterisco_de_poucos_dados() -> None:
    texto = montar_pacote(_dados(), pedido_padrao(_dados(), "?")).texto

    assert "## Meu canal (07/11/2026 a 04/12/2026, 28 dias)" in texto
    assert "| Vídeo | Tipo | Impressões | CTR | Views | Duração média | Retenção média | Inscritos |" in texto
    linha = next(l for l in texto.splitlines() if l.startswith("| Lovecraft"))
    assert "| Longo |" in linha and "4.123" in linha and "2,1%" in linha and "1.234" in linha
    assert "Lovecraft \\| o horror?" in linha  # a barra do título não quebra a tabela
    assert "Menos de 100 impressões" in texto  # o vídeo de 40 impressões tem CTR pouco confiável


def test_retencao_e_fontes_so_dos_videos_que_tem_esses_dados() -> None:
    texto = montar_pacote(_dados(), pedido_padrao(_dados(), "?")).texto

    assert "## Retenção e fontes de tráfego" in texto
    assert "### Lovecraft \\| o horror?" in texto
    assert "### Sem retenção" not in texto
    assert "| Meio (6:30) | 50% | 60 |" in texto
    assert "Maior queda" in texto
    assert "| Busca do YouTube | 300 | 75,0% | 1.200 |" in texto


def test_retencao_e_fontes_limitam_a_10_videos() -> None:
    videos = [_completo(f"v{i}", f"Vídeo {i}") for i in range(14)]
    dados = DadosDaIA(_relatorio(videos), None, [])

    texto = montar_pacote(dados, PedidoDaIA("?", frozenset({Bloco.RETENCAO}), 30)).texto

    assert texto.count("\n### Vídeo ") == 10
    assert "### Vídeo 9" in texto and "### Vídeo 10" not in texto
    assert "10 de 14" in texto  # diz que cortou


def test_outliers_vao_do_maior_para_o_menor_e_cortam_em_n_dizendo_de_quantos() -> None:
    dados = DadosDaIA(None, [_outlier(1, 5.0), _outlier(2, 40.0), _outlier(3, 12.5, TipoVideo.SHORT)], [])

    texto = montar_pacote(dados, PedidoDaIA("?", frozenset({Bloco.OUTLIERS}), 2)).texto

    assert "## Outliers do nicho (primeiros 2 de 3; razão = views ÷ mediana do canal)" in texto
    linhas = [l for l in texto.splitlines() if l.startswith("| ") and "x |" in l]
    assert [l.split("|")[1].strip() for l in linhas] == ["40,0x", "12,5x"]
    assert "Short" in linhas[1] and "Canal Um" in linhas[1] and "Título 3" in linhas[1]
    assert "Título 1" not in texto


def test_outliers_menos_que_n_mostram_todos() -> None:
    dados = DadosDaIA(None, [_outlier(1, 5.0)], [])

    texto = montar_pacote(dados, PedidoDaIA("?", frozenset({Bloco.OUTLIERS}), 30)).texto

    assert "(primeiros 1 de 1;" in texto


def test_palavras_vem_por_idioma() -> None:
    texto = montar_pacote(_dados(), PedidoDaIA("?", frozenset({Bloco.PALAVRAS}), 30)).texto

    assert "## Palavras-chave" in texto
    assert "- Português: horror cósmico, lovecraft" in texto
    assert "- Inglês: cosmic horror" in texto


def test_bloco_marcado_mas_sem_dado_e_ignorado_sem_quebrar() -> None:
    pacote = montar_pacote(_dados(completo=False), PedidoDaIA("?", frozenset(Bloco), 30))

    assert "## Meu canal" not in pacote.texto and "## Outliers" not in pacote.texto
    assert "## Regras de cautela" in pacote.texto


def test_so_entram_os_blocos_marcados_e_na_ordem_fixa() -> None:
    texto = montar_pacote(_dados(), PedidoDaIA("?", frozenset({Bloco.PALAVRAS, Bloco.FUNIL}), 30)).texto

    assert texto.index("## Meu canal") < texto.index("## Palavras-chave")
    assert "## Regras de cautela" not in texto and "## Outliers" not in texto


def test_contagem_e_alerta_acima_de_30000_caracteres() -> None:
    assert LIMITE_DE_CARACTERES == 30_000
    pequeno = montar_pacote(_dados(), pedido_padrao(_dados(), "?"))
    muitos = DadosDaIA(None, [_outlier(i, 100.0 - i * 0.01) for i in range(100)], [])
    grande = montar_pacote(muitos, PedidoDaIA("x" * 30_000, frozenset({Bloco.OUTLIERS}), 100))

    assert pequeno.caracteres == len(pequeno.texto) and not pequeno.acima_do_limite
    assert grande.caracteres > LIMITE_DE_CARACTERES and grande.acima_do_limite


def test_exatamente_no_limite_ainda_nao_alerta_e_um_a_mais_alerta() -> None:
    cabecalho = len("# Pedido\n\n")
    no_limite = montar_pacote(_dados(completo=False), PedidoDaIA("x" * (LIMITE_DE_CARACTERES - cabecalho - 1), frozenset(), 30))
    passou = montar_pacote(_dados(completo=False), PedidoDaIA("x" * (LIMITE_DE_CARACTERES - cabecalho), frozenset(), 30))

    assert no_limite.caracteres == LIMITE_DE_CARACTERES and not no_limite.acima_do_limite
    assert passou.caracteres == LIMITE_DE_CARACTERES + 1 and passou.acima_do_limite


# --- arquivo --------------------------------------------------------------------


def test_nome_do_arquivo_segue_o_padrao_dos_relatorios() -> None:
    assert nome_do_arquivo(datetime(2026, 12, 6, 10, 42)) == "2026-12-06_1042_pacote_ia"


# --- tela: textos fixos e ajudas -----------------------------------------------------


def test_a_nota_do_topo_diz_onde_ficam_os_dados_e_que_o_texto_final_e_do_usuario() -> None:
    assert NOTA_DA_AJUDA == (
        "Seus dados ficam no PC até você colar o texto numa IA. Quem os recebe é o serviço que você escolher: "
        "confira os termos dele. A IA ajuda a decidir, mas o texto final dos seus vídeos continua sendo seu."
    )


def test_textos_de_copia() -> None:
    assert TEXTO_COPIADO == "Copiado! Cole na IA que você usa."
    assert "Ctrl+C" in TEXTO_COPIA_FALHOU and "selecionado" in TEXTO_COPIA_FALHOU


def test_a_contagem_mostra_os_caracteres_e_vira_alerta_acima_do_limite() -> None:
    normal = texto_da_contagem(montar_pacote(_dados(), pedido_padrao(_dados(), "?")))
    grande = texto_da_contagem(
        montar_pacote(_dados(completo=False), PedidoDaIA("x" * 30_000, frozenset(), 30))
    )

    assert normal.texto.endswith(" caracteres") and not normal.alerta
    assert grande.alerta and "acima de 30.000" in grande.texto


def test_o_javascript_de_copiar_leva_o_texto_como_literal_seguro() -> None:
    texto = 'linha "um"\nlinha </script> `dois` ${x}'

    js = javascript_para_copiar(texto)

    assert js.startswith("return navigator.clipboard.writeText(")
    assert ".then(() => true).catch(() => false)" in js
    import json

    assert json.dumps(texto) in js  # aspas, quebras e crases ficam escapadas como texto, nunca como código


def test_o_javascript_de_selecionar_mira_o_elemento_da_previa() -> None:
    js = javascript_para_selecionar(42)

    assert "getElementById('c42')" in js and "selectNodeContents" in js


# --- salvar como .md e atalhos para os sites ----------------------------------------------


class _Gravador:
    def __init__(self, erro: OSError | None = None) -> None:
        self.erro = erro
        self.gravados: list[tuple[str, str]] = []

    def gravar_pacote_ia(self, texto: str, nome_base: str):
        from pathlib import Path

        if self.erro:
            raise self.erro
        self.gravados.append((texto, nome_base))
        return Path("C:/projeto/relatorios") / f"{nome_base}.md"


def test_salvar_grava_o_texto_da_previa_com_o_nome_do_padrao_e_mostra_o_caminho() -> None:
    gravador = _Gravador()

    resultado = salvar_da_tela("# Pedido\n", datetime(2026, 12, 6, 10, 42), gravador)

    assert gravador.gravados == [("# Pedido\n", "2026-12-06_1042_pacote_ia")]
    assert not resultado.erro and resultado.pasta is not None
    assert resultado.mensagem.startswith("Salvo em: ") and "2026-12-06_1042_pacote_ia.md" in resultado.mensagem


def test_erro_ao_salvar_vira_mensagem_em_portugues_e_nao_tem_pasta() -> None:
    resultado = salvar_da_tela("x", datetime(2026, 12, 6, 10, 42), _Gravador(PermissionError(13, "Permissão negada")))

    assert resultado.erro and resultado.pasta is None
    assert resultado.mensagem == "Não consegui salvar o pacote na pasta de relatórios: Permissão negada."


def test_os_atalhos_sao_so_os_tres_sites_e_nada_mais() -> None:
    assert SITES_DE_IA == {
        "Claude": "https://claude.ai",
        "ChatGPT": "https://chatgpt.com",
        "Gemini": "https://gemini.google.com",
    }


def test_abrir_site_da_ia_so_abre_os_enderecos_da_lista() -> None:
    abertos: list[str] = []

    assert abrir_site_da_ia("ChatGPT", abertos.append) is True
    assert abrir_site_da_ia("Outro", abertos.append) is False
    assert abrir_site_da_ia("claude", abertos.append) is False  # nome exato, não busca aproximada

    assert abertos == ["https://chatgpt.com"]
