from datetime import date

import pytest

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS, ResumoAlcance, resumir_alcance


def _linha(dia: int, video: str, impressoes: int, ctr: float) -> AlcanceDiario:
    return AlcanceDiario(date(2026, 12, dia), video, impressoes, ctr)


def test_sem_linhas_nao_ha_resumo() -> None:
    assert resumir_alcance([]) == []


def test_soma_impressoes_e_cliques_de_todos_os_dias_do_video() -> None:
    resumo = resumir_alcance([_linha(1, "a", 100, 0.05), _linha(2, "a", 200, 0.10)])

    assert resumo == [ResumoAlcance("a", impressoes=300, cliques=25, ctr=25 / 300)]


def test_ctr_e_ponderado_pelas_impressoes_e_nao_a_media_dos_dias() -> None:
    # Média simples daria 25,5%; o certo é 15 cliques em 1.010 impressões.
    [resumo] = resumir_alcance([_linha(1, "a", 10, 0.5), _linha(2, "a", 1000, 0.01)])

    assert resumo.cliques == 15
    assert resumo.ctr == pytest.approx(15 / 1010)


def test_cliques_sao_inteiros_mesmo_com_a_imprecisao_do_ctr_em_fracao() -> None:
    # Valor real do YouTube: 2325 impressões com CTR 0,0189247311827957 são 44 cliques.
    [resumo] = resumir_alcance([_linha(1, "a", 2325, 0.0189247311827957)])

    assert resumo.cliques == 44


def test_videos_vem_dos_mais_vistos_para_os_menos_vistos() -> None:
    resumo = resumir_alcance(
        [_linha(1, "pouco", 10, 0.0), _linha(1, "muito", 500, 0.02), _linha(1, "medio", 80, 0.0)]
    )

    assert [r.video_id for r in resumo] == ["muito", "medio", "pouco"]


def test_cada_video_tem_o_seu_resumo() -> None:
    resumo = resumir_alcance([_linha(1, "a", 10, 0.0), _linha(1, "b", 20, 0.5), _linha(2, "a", 5, 0.0)])

    por_video = {r.video_id: r for r in resumo}
    assert (por_video["a"].impressoes, por_video["b"].impressoes) == (15, 20)
    assert por_video["b"].cliques == 10


def test_video_sem_impressoes_tem_ctr_zero_e_nao_divide_por_zero() -> None:
    [resumo] = resumir_alcance([_linha(1, "a", 0, 0.0)])

    assert (resumo.impressoes, resumo.cliques, resumo.ctr) == (0, 0, 0.0)


def test_o_limite_de_poucos_dados_pode_ser_outro() -> None:
    [resumo] = resumir_alcance([_linha(1, "a", 150, 0.0)], limite_poucos_dados=200)

    assert resumo.limite_poucos_dados == 200
    assert resumo.poucos_dados is True  # 150 < 200


def test_sem_informar_o_limite_vale_o_padrao() -> None:
    [resumo] = resumir_alcance([_linha(1, "a", 150, 0.0)])

    assert resumo.limite_poucos_dados == LIMITE_POUCOS_DADOS
    assert resumo.poucos_dados is False


def test_poucos_dados_abaixo_do_limite_de_impressoes() -> None:
    abaixo = ResumoAlcance("a", LIMITE_POUCOS_DADOS - 1, 0, 0.0)
    no_limite = ResumoAlcance("b", LIMITE_POUCOS_DADOS, 0, 0.0)

    assert abaixo.poucos_dados is True
    assert no_limite.poucos_dados is False
