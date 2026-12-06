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


def test_confiar_nos_certificados_do_windows_grava_o_pacote_na_pasta_de_dados(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    pacote = tmp_path / "dados" / "certificados_do_sistema.pem"
    chamadas: list[Path] = []
    monkeypatch.setattr(composicao, "CAMINHO_PACOTE_DE_CERTIFICADOS", pacote)
    monkeypatch.setattr(composicao, "_confiar_nos_certificados", chamadas.append)

    composicao.confiar_nos_certificados_do_windows()

    assert chamadas == [pacote]


def test_falha_ao_gravar_o_pacote_nao_impede_o_app_de_abrir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def falhar(destino: Path) -> None:
        raise PermissionError("pasta bloqueada")

    monkeypatch.setattr(composicao, "_confiar_nos_certificados", falhar)

    composicao.confiar_nos_certificados_do_windows()  # não pode levantar


def test_pacote_de_certificados_fica_em_dados_que_o_git_ignora() -> None:
    assert composicao.CAMINHO_PACOTE_DE_CERTIFICADOS.parent == composicao.RAIZ_DO_PROJETO / "dados"


def test_precisa_refazer_login_quando_o_login_venceu_ou_nao_existe() -> None:
    from sonda.infraestrutura.youtube.login import ClienteAusente, LoginAusente, LoginVencido

    assert composicao.precisa_refazer_login(LoginVencido("venceu")) is True
    assert composicao.precisa_refazer_login(LoginAusente("não há")) is True
    assert composicao.precisa_refazer_login(ClienteAusente("sem client")) is False  # refazer não resolve
    assert composicao.precisa_refazer_login(OSError("rede")) is False
