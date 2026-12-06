"""Confere, sem rede, quais peças da configuração já estão em config/segredos/."""

from pathlib import Path

from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.infraestrutura.segredos import ChaveAusente, ler_chave


def ler_estado_da_configuracao(
    pasta_segredos: Path, caminho_chave: Path, caminho_token: Path
) -> EstadoConfiguracao:
    return EstadoConfiguracao(
        chave=_chave_pronta(caminho_chave),
        clientes=len(list(pasta_segredos.glob("client_secret*.json"))),
        login=caminho_token.is_file(),
    )


def _chave_pronta(caminho: Path) -> bool:
    try:
        ler_chave(caminho)
    except ChaveAusente:
        return False
    return True
