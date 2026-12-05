from pathlib import Path

import pytest

from sonda import composicao
from sonda.infraestrutura.segredos import ChaveAusente


def test_fonte_de_titulos_nao_exige_a_chave_ate_alguem_pedir_titulos(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(composicao, "CAMINHO_CHAVE", tmp_path / "nao_existe.txt")

    fonte = composicao.fonte_de_titulos()  # não pode levantar: ainda não leu a chave

    with pytest.raises(ChaveAusente):
        fonte.videos_por_ids(["abc"])
