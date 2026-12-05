"""Lê o CSV do relatório de alcance (channel_reach_basic_a1): uma linha por vídeo e dia."""

import csv
from datetime import datetime

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.erros import ErroSonda

COLUNAS = (
    "date",
    "video_id",
    "video_thumbnail_impressions",
    "video_thumbnail_impressions_ctr",
)


class FormatoInesperado(ErroSonda):
    """O arquivo do YouTube não tem o formato que a Sonda conhece."""


def ler_csv_alcance(texto: str) -> list[AlcanceDiario]:
    leitor = csv.DictReader(texto.lstrip("﻿").splitlines())
    if leitor.fieldnames is None:
        return []
    faltando = [coluna for coluna in COLUNAS if coluna not in leitor.fieldnames]
    if faltando:
        raise FormatoInesperado(
            "O relatório do YouTube veio sem a coluna " + ", ".join(faltando) + ". "
            "O formato pode ter mudado; nada foi guardado."
        )
    return [_linha(registro, numero) for numero, registro in enumerate(leitor, start=2)]


def _linha(registro: dict[str, str], numero: int) -> AlcanceDiario:
    try:
        return AlcanceDiario(
            dia=datetime.strptime(registro["date"], "%Y%m%d").date(),
            video_id=registro["video_id"],
            impressoes=int(registro["video_thumbnail_impressions"]),
            ctr=float(registro["video_thumbnail_impressions_ctr"]),
        )
    except ValueError:
        raise FormatoInesperado(
            f"Valor inesperado na linha {numero} do relatório do YouTube. Nada foi guardado."
        ) from None
