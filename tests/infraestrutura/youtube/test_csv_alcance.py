from datetime import date

import pytest

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.erros import ErroSonda
from sonda.infraestrutura.youtube.csv_alcance import ler_csv_alcance

# Formato real do relatório channel_reach_basic_a1 (conferido em 04/12/2026), com IDs inventados.
CABECALHO = "date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr"


def test_le_uma_linha_por_video_com_data_impressoes_e_ctr() -> None:
    texto = f"{CABECALHO}\n20261203,UCcanal,video_aaaaa,19,0\n20261203,UCcanal,video_bbbbb,26,0.0385\n"

    assert ler_csv_alcance(texto) == [
        AlcanceDiario(date(2026, 12, 3), "video_aaaaa", 19, 0.0),
        AlcanceDiario(date(2026, 12, 3), "video_bbbbb", 26, 0.0385),
    ]


def test_arquivo_vazio_ou_so_com_cabecalho_nao_tem_linhas() -> None:
    assert ler_csv_alcance("") == []
    assert ler_csv_alcance(CABECALHO + "\n") == []


def test_aceita_quebra_de_linha_do_windows_e_marca_de_ordem_de_bytes() -> None:
    texto = f"﻿{CABECALHO}\r\n20261203,UCcanal,video_aaaaa,5,0\r\n"

    assert ler_csv_alcance(texto) == [AlcanceDiario(date(2026, 12, 3), "video_aaaaa", 5, 0.0)]


def test_coluna_que_sumiu_avisa_em_vez_de_chutar() -> None:
    texto = "date,channel_id,video_id,video_thumbnail_impressions\n20261203,UCcanal,v,5\n"

    with pytest.raises(ErroSonda, match="video_thumbnail_impressions_ctr"):
        ler_csv_alcance(texto)


def test_valor_que_nao_e_numero_avisa_com_a_linha() -> None:
    texto = f"{CABECALHO}\n20261203,UCcanal,video_aaaaa,muitas,0\n"

    with pytest.raises(ErroSonda, match="linha 2"):
        ler_csv_alcance(texto)
