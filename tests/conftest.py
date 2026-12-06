from pathlib import Path

import pytest

from sonda import composicao


@pytest.fixture(autouse=True)
def banco_isolado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste pode ler nem gravar o dados/sonda.db de verdade."""
    monkeypatch.setattr(composicao, "CAMINHO_BANCO", tmp_path / "banco_do_teste" / "sonda.db")


@pytest.fixture(autouse=True)
def token_isolado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste pode olhar o token de login de verdade (a data dele muda o aviso de vencimento)."""
    monkeypatch.setattr(composicao, "CAMINHO_TOKEN", tmp_path / "token_do_teste" / "token_analytics.json")
