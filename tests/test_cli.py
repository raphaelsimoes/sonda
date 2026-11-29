import pytest

from sonda.apresentacao.cli import SUBCOMANDOS, criar_parser, main


@pytest.mark.parametrize("comando", SUBCOMANDOS)
def test_reconhece_cada_subcomando(comando: str) -> None:
    args = criar_parser().parse_args([comando])
    assert args.comando == comando


def test_sem_subcomando_mostra_erro() -> None:
    with pytest.raises(SystemExit) as saida:
        main([])
    assert saida.value.code == 2


def test_subcomando_nao_implementado_retorna_1(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["canal"]) == 1
    assert "ainda não foi implementado" in capsys.readouterr().err
