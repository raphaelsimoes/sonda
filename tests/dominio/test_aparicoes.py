from sonda.dominio.aparicoes import Achado, contar_aparicoes


def _achado(video_id: str, canal_id: str) -> Achado:
    return Achado(video_id=video_id, canal_id=canal_id)


def test_canal_em_dois_termos_guarda_os_dois_na_ordem_em_que_apareceram() -> None:
    achados = [
        ("lovecraft", [_achado("v1", "A")]),
        ("cthulhu", [_achado("v2", "A")]),
    ]
    assert contar_aparicoes(achados) == {"A": ("lovecraft", "cthulhu")}


def test_varios_videos_do_mesmo_canal_no_mesmo_termo_contam_uma_vez() -> None:
    achados = [("lovecraft", [_achado("v1", "A"), _achado("v2", "A"), _achado("v3", "A")])]
    assert contar_aparicoes(achados) == {"A": ("lovecraft",)}


def test_o_mesmo_termo_buscado_duas_vezes_conta_uma_vez_ignorando_a_caixa() -> None:
    # "cthulhu" em pt e "Cthulhu" em en são buscas diferentes, mas o mesmo termo.
    achados = [
        ("cthulhu", [_achado("v1", "A")]),
        ("Cthulhu", [_achado("v2", "A")]),
    ]
    assert contar_aparicoes(achados) == {"A": ("cthulhu",)}


def test_cada_canal_tem_os_seus_termos() -> None:
    achados = [
        ("lovecraft", [_achado("v1", "A"), _achado("v2", "B")]),
        ("cthulhu", [_achado("v3", "A")]),
    ]
    assert contar_aparicoes(achados) == {"A": ("lovecraft", "cthulhu"), "B": ("lovecraft",)}


def test_busca_sem_resultado_nao_cria_canal() -> None:
    assert contar_aparicoes([("lovecraft", [])]) == {}
