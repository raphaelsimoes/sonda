"""Leitura do sonda.toml (configuração sem segredos)."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sonda.dominio.erros import ErroSonda
from sonda.dominio.outliers import Limiares


class ErroDeConfiguracao(ErroSonda):
    """Configuração ausente ou inválida, com mensagem pronta para mostrar."""


@dataclass(frozen=True)
class Configuracao:
    limiares: Limiares
    palavras_pt: list[str]
    palavras_en: list[str]


def carregar_configuracao(caminho: Path) -> Configuracao:
    dados = _ler_toml(caminho)
    return Configuracao(
        limiares=Limiares(
            razao_minima=float(_valor(dados, "outliers", "razao_minima", (int, float))),
            idade_minima_dias=_valor(dados, "outliers", "idade_minima_dias", int),
            videos_minimos_canal=_valor(dados, "outliers", "videos_minimos_canal", int),
            vizinhos=_valor(dados, "outliers", "vizinhos", int),
        ),
        palavras_pt=_valor(dados, "descoberta", "palavras_pt", list),
        palavras_en=_valor(dados, "descoberta", "palavras_en", list),
    )


def _ler_toml(caminho: Path) -> dict[str, Any]:
    try:
        with caminho.open("rb") as arquivo:
            return tomllib.load(arquivo)
    except FileNotFoundError:
        raise ErroDeConfiguracao(f"Arquivo de configuração não encontrado: {caminho}") from None
    except tomllib.TOMLDecodeError as erro:
        raise ErroDeConfiguracao(f"TOML inválido em {caminho}: {erro}") from None


def _valor(dados: dict[str, Any], secao: str, chave: str, tipos: type | tuple[type, ...]) -> Any:
    nome = f"{secao}.{chave}"
    try:
        valor = dados[secao][chave]
    except KeyError:
        raise ErroDeConfiguracao(f"Falta a chave '{nome}' no sonda.toml.") from None
    # bool é subclasse de int no Python: `true` não pode passar como número.
    if isinstance(valor, bool) or not isinstance(valor, tipos):
        raise ErroDeConfiguracao(f"Valor inválido em '{nome}': {valor!r}.")
    return valor
