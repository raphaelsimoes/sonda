import pytest

from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao, audiencia_em, maior_queda


def _curva(*audiencias: float) -> CurvaDeRetencao:
    """Pontos igualmente espaçados: o primeiro em 1/n do vídeo, o último no fim."""
    n = len(audiencias)
    pontos = [PontoDeRetencao((i + 1) / n, a, None) for i, a in enumerate(audiencias)]
    return CurvaDeRetencao("abc", pontos)


def test_audiencia_num_ponto_exato() -> None:
    curva = _curva(1.0, 0.8, 0.6, 0.4)

    assert audiencia_em(curva, 0.5) == pytest.approx(0.8)


def test_audiencia_entre_dois_pontos_e_interpolada() -> None:
    curva = _curva(1.0, 0.8, 0.6, 0.4)  # 25%: 1.0, 50%: 0.8

    assert audiencia_em(curva, 0.375) == pytest.approx(0.9)


def test_antes_do_primeiro_ponto_vale_o_primeiro() -> None:
    assert audiencia_em(_curva(1.0, 0.5), 0.0) == pytest.approx(1.0)


def test_depois_do_ultimo_ponto_vale_o_ultimo() -> None:
    assert audiencia_em(_curva(1.0, 0.5), 1.5) == pytest.approx(0.5)


def test_pontos_fora_de_ordem_sao_ordenados() -> None:
    pontos = [PontoDeRetencao(1.0, 0.4, None), PontoDeRetencao(0.5, 0.8, None)]

    assert audiencia_em(CurvaDeRetencao("abc", pontos), 0.5) == pytest.approx(0.8)


def test_curva_vazia_nao_tem_audiencia() -> None:
    with pytest.raises(ValueError):
        audiencia_em(CurvaDeRetencao("abc", []), 0.5)


def test_maior_queda_diz_onde_o_publico_mais_saiu() -> None:
    curva = _curva(1.0, 0.9, 0.5, 0.45)  # a maior queda é do 2º para o 3º ponto

    inicio, fim, queda = maior_queda(curva)  # type: ignore[misc]

    assert (inicio, fim) == (0.5, 0.75)
    assert queda == pytest.approx(0.4)


def test_maior_queda_sem_queda_nenhuma_devolve_none() -> None:
    assert maior_queda(_curva(0.5, 0.6, 0.7)) is None


def test_maior_queda_com_menos_de_dois_pontos_devolve_none() -> None:
    assert maior_queda(_curva(1.0)) is None


# --- momentos-chave -------------------------------------------------------

from sonda.dominio.retencao import momento_do_video, momentos_da_curva  # noqa: E402


def test_momentos_com_duracao_usam_segundos_meio_e_fim() -> None:
    momentos = momentos_da_curva(780)

    assert [rotulo for rotulo, _ in momentos] == [
        "0:15", "0:30", "1:00", "1:30", "Meio (6:30)", "Fim (13:00)",
    ]
    assert momentos[0][1] == pytest.approx(15 / 780)
    assert momentos[-2][1] == 0.5 and momentos[-1][1] == 1.0


def test_momentos_nao_passam_do_fim_do_video() -> None:
    assert [r for r, _ in momentos_da_curva(45)] == ["0:15", "0:30", "Meio (0:22)", "Fim (0:45)"]


def test_momentos_sem_duracao_usam_porcentagem_do_video() -> None:
    assert [r for r, _ in momentos_da_curva(None)] == [
        "5% do vídeo", "10% do vídeo", "25% do vídeo", "50% do vídeo", "75% do vídeo", "100% do vídeo",
    ]


def test_momento_do_video_em_tempo_ou_porcentagem() -> None:
    assert momento_do_video(0.5, 780) == "6:30"
    assert momento_do_video(0.5, None) == "50% do vídeo"
