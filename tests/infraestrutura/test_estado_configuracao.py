from pathlib import Path

from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.infraestrutura.estado_configuracao import ler_estado_da_configuracao


def _ler(pasta: Path) -> EstadoConfiguracao:
    return ler_estado_da_configuracao(
        pasta, pasta / "chave.txt", pasta / "token.json"
    )


def test_pasta_vazia_nao_tem_nada_pronto(tmp_path: Path) -> None:
    estado = _ler(tmp_path)

    assert estado == EstadoConfiguracao(chave=False, clientes=0, login=False)
    assert not estado.tudo_pronto


def test_tudo_no_lugar_esta_pronto(tmp_path: Path) -> None:
    (tmp_path / "chave.txt").write_text("AIzaDeTeste\n", encoding="utf-8")
    (tmp_path / "client_secret_123.json").write_text("{}", encoding="utf-8")
    (tmp_path / "token.json").write_text("{}", encoding="utf-8")

    estado = _ler(tmp_path)

    assert estado == EstadoConfiguracao(chave=True, clientes=1, login=True)
    assert estado.tudo_pronto


def test_chave_vazia_conta_como_falta(tmp_path: Path) -> None:
    (tmp_path / "chave.txt").write_text("  \n", encoding="utf-8")

    assert _ler(tmp_path).chave is False


def test_mais_de_um_client_nao_esta_pronto(tmp_path: Path) -> None:
    (tmp_path / "chave.txt").write_text("AIzaDeTeste", encoding="utf-8")
    (tmp_path / "client_secret_a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "client_secret_b.json").write_text("{}", encoding="utf-8")
    (tmp_path / "token.json").write_text("{}", encoding="utf-8")

    estado = _ler(tmp_path)

    assert estado.clientes == 2
    assert not estado.tudo_pronto


def test_pasta_que_nao_existe_nao_quebra(tmp_path: Path) -> None:
    estado = _ler(tmp_path / "nao_existe")

    assert estado == EstadoConfiguracao(chave=False, clientes=0, login=False)
