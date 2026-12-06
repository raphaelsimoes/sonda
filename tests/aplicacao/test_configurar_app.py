import json

import pytest

from sonda.aplicacao.configurar_app import (
    ChaveInvalida,
    ClienteInvalido,
    ClienteJaExiste,
    importar_cliente,
    salvar_chave,
)
from sonda.dominio.erros import ErroSonda


class FalsoConferidor:
    def __init__(self, erro: Exception | None = None) -> None:
        self.conferidas: list[str] = []
        self._erro = erro

    def conferir(self, chave: str) -> None:
        self.conferidas.append(chave)
        if self._erro:
            raise self._erro


class SegredosFalsos:
    def __init__(self, clientes: int = 0) -> None:
        self.chave: str | None = None
        self.cliente: str | None = None
        self.clientes = clientes
        self.arquivados = 0

    def salvar_chave(self, chave: str) -> None:
        self.chave = chave

    def quantos_clientes(self) -> int:
        return self.clientes

    def arquivar_clientes(self) -> None:
        self.arquivados += self.clientes
        self.clientes = 0

    def guardar_cliente(self, conteudo: str) -> None:
        self.cliente = conteudo
        self.clientes += 1


def _cliente(tipo: str = "installed") -> str:
    return json.dumps({tipo: {"client_id": "id.apps.googleusercontent.com", "client_secret": "segredo"}})


# --- chave -------------------------------------------------------------------


def test_chave_valida_e_testada_e_gravada() -> None:
    conferidor, segredos = FalsoConferidor(), SegredosFalsos()

    salvar_chave("  AIzaChaveDeTeste \n", conferidor, segredos)

    assert conferidor.conferidas == ["AIzaChaveDeTeste"]
    assert segredos.chave == "AIzaChaveDeTeste"


def test_chave_recusada_pela_api_nao_e_gravada() -> None:
    segredos = SegredosFalsos()

    with pytest.raises(ChaveInvalida):
        salvar_chave("AIzaRuim", FalsoConferidor(ChaveInvalida("A API recusou a chave.")), segredos)

    assert segredos.chave is None


def test_chave_vazia_pede_para_colar_e_nem_chama_a_api() -> None:
    conferidor, segredos = FalsoConferidor(), SegredosFalsos()

    with pytest.raises(ChaveInvalida, match="Cole a chave"):
        salvar_chave("   ", conferidor, segredos)

    assert conferidor.conferidas == [] and segredos.chave is None


def test_chave_com_espacos_no_meio_e_recusada_antes_de_gastar_cota() -> None:
    conferidor = FalsoConferidor()

    with pytest.raises(ChaveInvalida, match="espaço"):
        salvar_chave("AIza chave partida", conferidor, SegredosFalsos())

    assert conferidor.conferidas == []


def test_chave_entre_aspas_perde_as_aspas() -> None:
    conferidor = FalsoConferidor()

    salvar_chave('"AIzaChave"', conferidor, SegredosFalsos())

    assert conferidor.conferidas == ["AIzaChave"]


def test_erro_de_cota_ou_rede_na_validacao_passa_como_veio_e_nao_grava() -> None:
    segredos = SegredosFalsos()

    with pytest.raises(ErroSonda, match="cota"):
        salvar_chave("AIza", FalsoConferidor(ErroSonda("A cota diária acabou.")), segredos)

    assert segredos.chave is None


# --- client OAuth ---------------------------------------------------------------


def test_cliente_de_aplicativo_para_computador_e_guardado() -> None:
    segredos = SegredosFalsos()

    importar_cliente(_cliente(), segredos)

    assert segredos.cliente == _cliente()


def test_cliente_do_tipo_web_e_recusado_com_a_orientacao() -> None:
    segredos = SegredosFalsos()

    with pytest.raises(ClienteInvalido, match="Aplicativo para computador"):
        importar_cliente(_cliente("web"), segredos)

    assert segredos.cliente is None


@pytest.mark.parametrize("conteudo", ["isto não é json", "[]", "{}", json.dumps({"installed": {}})])
def test_arquivo_que_nao_e_um_client_e_recusado_sem_mostrar_o_conteudo(conteudo: str) -> None:
    with pytest.raises(ClienteInvalido) as erro:
        importar_cliente(conteudo, SegredosFalsos())

    assert conteudo not in str(erro.value)
    assert "client" in str(erro.value).lower()


def test_cliente_nunca_aparece_na_mensagem_de_erro() -> None:
    conteudo = json.dumps({"web": {"client_id": "id-secreto", "client_secret": "segredo-secreto"}})

    with pytest.raises(ClienteInvalido) as erro:
        importar_cliente(conteudo, SegredosFalsos())

    assert "segredo-secreto" not in str(erro.value) and "id-secreto" not in str(erro.value)


def test_ja_existindo_um_client_pede_confirmacao_para_trocar() -> None:
    segredos = SegredosFalsos(clientes=1)

    with pytest.raises(ClienteJaExiste):
        importar_cliente(_cliente(), segredos)

    assert segredos.cliente is None and segredos.arquivados == 0


def test_trocar_arquiva_o_antigo_em_vez_de_apagar_e_guarda_o_novo() -> None:
    segredos = SegredosFalsos(clientes=1)

    importar_cliente(_cliente(), segredos, substituir=True)

    assert segredos.arquivados == 1
    assert segredos.cliente == _cliente()
    assert segredos.clientes == 1


def test_cliente_invalido_nao_arquiva_o_antigo_mesmo_ao_trocar() -> None:
    segredos = SegredosFalsos(clientes=1)

    with pytest.raises(ClienteInvalido):
        importar_cliente("lixo", segredos, substituir=True)

    assert segredos.arquivados == 0 and segredos.clientes == 1
