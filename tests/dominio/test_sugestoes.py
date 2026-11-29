from sonda.dominio.palavras import Idioma
from sonda.dominio.sugestoes import sugerir_termos


def _termos(titulos: list[str], **opcoes: object) -> list[str]:
    return [s.termo for s in sugerir_termos(titulos, **opcoes)]  # type: ignore[arg-type]


def test_palavra_que_aparece_em_varios_titulos_e_sugerida_com_a_contagem() -> None:
    sugestoes = sugerir_termos(["Ranking dos contos", "Ranking de filmes", "Outro assunto"])
    assert [(s.termo, s.titulos) for s in sugestoes] == [("ranking", 2)]


def test_palavra_que_aparece_em_um_titulo_so_nao_e_sugerida_por_padrao() -> None:
    assert _termos(["Ranking dos contos", "Outro assunto"]) == []


def test_o_minimo_de_titulos_e_ajustavel() -> None:
    titulos = ["Ranking dos contos", "Outro assunto"]
    assert "ranking dos contos" in _termos(titulos, minimo_titulos=1)


def test_repetir_a_palavra_no_mesmo_titulo_conta_um_titulo_so() -> None:
    assert _termos(["Ranking ranking ranking", "Outro assunto"]) == []


def test_expressao_de_duas_palavras_engole_a_palavra_solta_de_mesma_contagem() -> None:
    titulos = ["O horror cósmico explicado", "Horror cósmico na prática", "Música"]
    assert _termos(titulos) == ["horror cósmico"]


def test_palavra_solta_com_contagem_maior_continua_sendo_sugerida() -> None:
    titulos = ["Horror cósmico", "Horror cósmico agora", "Horror de casa"]
    termos = _termos(titulos)
    assert "horror cósmico" in termos
    assert "horror" in termos


def test_palavra_vazia_nao_comeca_nem_termina_a_expressao_mas_pode_ficar_no_meio() -> None:
    titulos = ["Mitos de Cthulhu hoje", "Os mitos de Cthulhu aqui"]
    assert _termos(titulos) == ["mitos de cthulhu"]


def test_numeros_e_palavras_curtas_nao_viram_sugestao() -> None:
    titulos = ["Top 10 da IA", "Top 10 da IA de novo"]
    assert _termos(titulos) == ["top"]


def test_acento_e_caixa_sao_ignorados_na_contagem_e_vale_a_primeira_grafia() -> None:
    titulos = ["HORROR CÓSMICO real", "horror cosmico simples"]
    sugestoes = sugerir_termos(titulos)
    assert [(s.termo, s.titulos) for s in sugestoes] == [("horror cósmico", 2)]


def test_a_pontuacao_separa_trechos_e_nao_cria_expressoes_falsas() -> None:
    titulos = ["Ranking: contos curtos", "Ranking: contos longos"]
    termos = _termos(titulos)
    assert "ranking contos" not in termos
    assert "ranking" in termos and "contos" in termos


def test_ordena_por_titulos_depois_expressao_maior_depois_alfabetica() -> None:
    titulos = ["alfa"] * 3 + ["beta"] * 2 + ["cobra"] * 2 + ["gamma delta"] * 2
    assert _termos(titulos) == ["alfa", "gamma delta", "beta", "cobra"]


def test_o_maximo_corta_a_lista() -> None:
    titulos = ["alfa beta gama delta"] * 3
    assert len(_termos(titulos)) == 2
    assert len(_termos(titulos, maximo=1)) == 1


def test_termo_ja_cadastrado_nao_volta_ignorando_caixa_e_acento() -> None:
    titulos = ["Horror cósmico", "Horror cósmico agora"]
    assert "horror cósmico" not in _termos(titulos, ja_cadastrados=["HORROR COSMICO"])


def test_termo_contido_num_cadastrado_tambem_nao_volta() -> None:
    titulos = ["Mitos de Cthulhu", "Mitos de Cthulhu agora"]
    termos = _termos(titulos, ja_cadastrados=["mitos de cthulhu"])
    assert termos == []


def test_expressao_que_contem_um_cadastrado_continua_valendo() -> None:
    titulos = ["Contos de Lovecraft", "Contos de Lovecraft agora"]
    assert "contos de lovecraft" in _termos(titulos, ja_cadastrados=["lovecraft"])


def test_idioma_vem_das_palavras_vazias_dos_titulos() -> None:
    em_portugues = sugerir_termos(["Os mitos sobre ranking", "Os mitos de ranking"])
    em_ingles = sugerir_termos(["The myths about ranking", "The myths of ranking"])
    assert {s.idioma for s in em_portugues} == {Idioma.PT}
    assert {s.idioma for s in em_ingles} == {Idioma.EN}


def test_sem_palavras_vazias_o_idioma_fica_indefinido() -> None:
    sugestoes = sugerir_termos(["Cthulhu Mythos", "Cthulhu Mythos Explained"])
    assert sugestoes
    assert {s.idioma for s in sugestoes} == {None}


def test_lista_vazia_de_titulos_nao_sugere_nada() -> None:
    assert sugerir_termos([]) == []
