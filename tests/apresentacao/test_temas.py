import re

from sonda.apresentacao.temas import (
    TEMA_PADRAO,
    TEMAS,
    cor_valida,
    css_do_tema,
    texto_sobre,
    tema_escuro,
    variaveis_do_tema,
)


def test_ha_tres_temas_e_o_padrao_e_o_neutro_escuro() -> None:
    assert [t.id for t in TEMAS] == ["neutro-escuro", "neutro-claro", "gabinete"]
    assert [t.nome for t in TEMAS] == ["Neutro escuro", "Neutro claro", "Gabinete do Indizível"]
    assert TEMA_PADRAO == "neutro-escuro"


def test_so_o_neutro_claro_nao_e_escuro() -> None:
    assert [tema_escuro(t.id) for t in TEMAS] == [True, False, True]
    assert tema_escuro("inexistente") is True  # cai no padrão, que é escuro


def test_todo_tema_define_as_mesmas_variaveis() -> None:
    conjuntos = [set(t.variaveis) for t in TEMAS]

    assert conjuntos[0] == conjuntos[1] == conjuntos[2]
    for esperada in ("--fundo", "--lateral", "--cartao", "--linha", "--texto", "--suave", "--destaque",
                     "--no-destaque", "--ok", "--aviso", "--erro", "--f-titulo", "--f-rotulo"):
        assert esperada in conjuntos[0]


def test_valores_exatos_do_destaque_de_cada_tema() -> None:
    destaques = {t.id: t.variaveis["--destaque"] for t in TEMAS}

    assert destaques == {"neutro-escuro": "#6C8CFF", "neutro-claro": "#3B5BDB", "gabinete": "#B08D3C"}
    gabinete = variaveis_do_tema("gabinete")
    assert gabinete["--fundo"] == "#0E1412" and gabinete["--texto"] == "#D9CBA6"
    assert "Cormorant Garamond" in gabinete["--f-titulo"] and "Courier Prime" in gabinete["--f-rotulo"]
    assert "Inter" in variaveis_do_tema("neutro-claro")["--f-titulo"]


def test_cor_valida_exige_hexadecimal_de_seis_digitos() -> None:
    assert cor_valida("#6C8CFF") and cor_valida("#6c8cff")
    for ruim in ("6C8CFF", "#6C8C", "#GGGGGG", "", "azul", "#6C8CFF00", None):
        assert not cor_valida(ruim)


def test_texto_sobre_a_cor_escolhe_claro_ou_escuro_pelo_contraste() -> None:
    assert texto_sobre("#FFFFFF") == "#10131A"  # fundo claro, texto escuro
    assert texto_sobre("#F5D90A") == "#10131A"  # amarelo
    assert texto_sobre("#000000") == "#FFFFFF"
    assert texto_sobre("#1F3A93") == "#FFFFFF"  # azul escuro


def test_cor_de_destaque_do_usuario_troca_o_destaque_e_o_texto_sobre_ele() -> None:
    padrao = variaveis_do_tema("neutro-claro")
    escolhida = variaveis_do_tema("neutro-claro", "#f5d90a")

    assert escolhida["--destaque"] == "#F5D90A" and escolhida["--no-destaque"] == "#10131A"
    assert escolhida["--fundo"] == padrao["--fundo"]  # o resto do tema não muda


def test_cor_invalida_ou_tema_desconhecido_caem_no_padrao() -> None:
    padrao = variaveis_do_tema(TEMA_PADRAO)

    assert variaveis_do_tema("inexistente") == padrao
    assert variaveis_do_tema(TEMA_PADRAO, "azul") == padrao
    assert variaveis_do_tema(TEMA_PADRAO, None) == padrao


def test_css_do_tema_vira_um_bloco_root_com_todas_as_variaveis() -> None:
    css = css_do_tema("gabinete", "#112233")

    assert css.startswith(":root{") and css.endswith("}")
    assert "--destaque:#112233;" in css and "--fundo:#0E1412;" in css
    assert len(re.findall(r"--[a-z0-9-]+:", css)) == len(variaveis_do_tema("gabinete"))
