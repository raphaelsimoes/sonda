from pathlib import Path

import pytest

from sonda import composicao


@pytest.fixture(autouse=True)
def banco_isolado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste pode ler nem gravar o dados/sonda.db de verdade."""
    monkeypatch.setattr(composicao, "CAMINHO_BANCO", tmp_path / "banco_do_teste" / "sonda.db")
