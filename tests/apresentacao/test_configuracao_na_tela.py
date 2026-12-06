from sonda.apresentacao.configuracao_na_tela import (
    GUIA_DO_CLOUD_CONSOLE,
    abrir_na_configuracao,
    passos_da_configuracao,
    resumo_da_configuracao,
)
from sonda.dominio.estado_configuracao import EstadoConfiguracao

TUDO = EstadoConfiguracao(chave=True, clientes=1, login=True)
NADA = EstadoConfiguracao(chave=False, clientes=0, login=False)


def test_tres_passos_na_ordem_chave_client_login() -> None:
    passos = passos_da_configuracao(NADA)

    assert [p.nome for p in passos] == ["Chave da Data API", "Client OAuth", "Login do canal"]
    assert [p.pronto for p in passos] == [False, False, False]


def test_passo_pronto_diz_ok_e_o_login_lembra_dos_7_dias() -> None:
    chave, client, login = passos_da_configuracao(TUDO)

    assert [p.pronto for p in (chave, client, login)] == [True, True, True]
    assert "7 dias" in login.detalhe


def test_passo_que_falta_diz_o_que_fazer_na_tela_e_nao_no_terminal() -> None:
    for passo in passos_da_configuracao(NADA):
        assert passo.detalhe
        assert "poetry" not in passo.detalhe and "config/segredos" not in passo.detalhe


def test_mais_de_um_client_e_um_problema_que_o_app_explica() -> None:
    _, client, _ = passos_da_configuracao(EstadoConfiguracao(chave=True, clientes=2, login=True))

    assert client.pronto is False
    assert "mais de um" in client.detalhe


def test_o_resumo_conta_o_que_falta() -> None:
    assert resumo_da_configuracao(TUDO) == "Tudo pronto: o app já pode atualizar os dados do canal."
    assert resumo_da_configuracao(NADA) == "Faltam 3 passos."
    assert resumo_da_configuracao(EstadoConfiguracao(chave=True, clientes=1, login=False)) == "Falta 1 passo."


def test_so_abre_na_configuracao_quando_falta_algo() -> None:
    assert abrir_na_configuracao(NADA) is True
    assert abrir_na_configuracao(TUDO) is False


def test_o_guia_do_cloud_console_manda_ficar_em_modo_de_teste() -> None:
    guia = " ".join(GUIA_DO_CLOUD_CONSOLE)

    assert len(GUIA_DO_CLOUD_CONSOLE) >= 6
    assert "yt-analytics.readonly" in guia
    assert "Aplicativo para computador" in guia
    assert "Usuários de teste" in guia
    assert "modo de teste" in guia and "7 dias" in guia
    assert "Publicar app" in guia  # a armadilha que já pegamos
