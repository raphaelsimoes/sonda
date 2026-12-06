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


def test_a_guarda_de_segredos_grava_onde_a_leitura_procura(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from sonda.infraestrutura.segredos import ler_chave

    monkeypatch.setattr(composicao, "PASTA_SEGREDOS", tmp_path)
    monkeypatch.setattr(composicao, "CAMINHO_CHAVE", tmp_path / "chave_data_api.txt")

    composicao.guarda_de_segredos().salvar_chave("AIzaDeTeste")
    composicao.guarda_de_segredos().guardar_cliente("{}")

    assert ler_chave(composicao.CAMINHO_CHAVE) == "AIzaDeTeste"
    assert composicao.estado_da_configuracao().clientes == 1
    assert composicao.estado_da_configuracao().chave is True


def test_o_conferidor_de_chave_e_o_da_data_api() -> None:
    from sonda.infraestrutura.youtube.conferidor_de_chave import ConferidorDeChaveDataApi

    assert isinstance(composicao.conferidor_de_chave(), ConferidorDeChaveDataApi)


def test_erro_de_configuracao_diz_qual_peca_falta() -> None:
    from sonda.infraestrutura.segredos import ChaveAusente
    from sonda.infraestrutura.youtube.login import ClienteAusente

    assert composicao.erro_de_configuracao(ClienteAusente("sem client")) == "cliente"
    assert composicao.erro_de_configuracao(ChaveAusente("sem chave")) == "chave"
    assert composicao.erro_de_configuracao(OSError("rede")) is None


def test_login_bem_sucedido_registra_a_data_nos_ajustes(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime

    from sonda.aplicacao.validade_do_login import CHAVE_LOGIN_FEITO_EM

    agora = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(composicao, "localizar_cliente", lambda pasta: pasta)
    monkeypatch.setattr(composicao, "_fazer_login", lambda cliente, token: None)
    monkeypatch.setattr(composicao, "agora", lambda: agora)

    composicao.fazer_login()

    assert datetime.fromisoformat(composicao.repositorio_ajustes().ler(CHAVE_LOGIN_FEITO_EM)) == agora


def test_login_que_falha_nao_registra_data(monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda.aplicacao.validade_do_login import CHAVE_LOGIN_FEITO_EM

    def falhar(cliente, token):
        raise RuntimeError("o navegador foi fechado")

    monkeypatch.setattr(composicao, "localizar_cliente", lambda pasta: pasta)
    monkeypatch.setattr(composicao, "_fazer_login", falhar)

    with pytest.raises(RuntimeError):
        composicao.fazer_login()

    assert composicao.repositorio_ajustes().ler(CHAVE_LOGIN_FEITO_EM) is None


def test_status_do_login_usa_a_data_do_arquivo_do_token_quando_nao_ha_registro(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    from datetime import UTC, datetime, timedelta

    from sonda.dominio.validade_do_login import SituacaoDoLogin

    agora = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(composicao, "agora", lambda: agora)
    assert composicao.status_do_login().situacao is SituacaoDoLogin.DESCONHECIDO  # sem token

    composicao.CAMINHO_TOKEN.parent.mkdir(parents=True)
    composicao.CAMINHO_TOKEN.write_text("{}")
    feito = (agora - timedelta(days=6, hours=5)).timestamp()
    os.utime(composicao.CAMINHO_TOKEN, (feito, feito))

    assert composicao.status_do_login().situacao is SituacaoDoLogin.VENCE_EM_BREVE
