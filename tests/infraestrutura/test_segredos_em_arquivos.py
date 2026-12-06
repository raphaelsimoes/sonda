import json
import os
from pathlib import Path

from sonda.infraestrutura.estado_configuracao import ler_estado_da_configuracao
from sonda.infraestrutura.segredos import SegredosEmArquivos, ler_chave


def _segredos(pasta: Path) -> SegredosEmArquivos:
    return SegredosEmArquivos(pasta, pasta / "chave_data_api.txt")


def test_salvar_chave_cria_a_pasta_e_o_arquivo_que_ler_chave_le(tmp_path: Path) -> None:
    pasta = tmp_path / "config" / "segredos"

    _segredos(pasta).salvar_chave("AIzaDeTeste")

    assert ler_chave(pasta / "chave_data_api.txt") == "AIzaDeTeste"


def test_salvar_chave_de_novo_troca_a_chave(tmp_path: Path) -> None:
    segredos = _segredos(tmp_path)

    segredos.salvar_chave("AIzaVelha")
    segredos.salvar_chave("AIzaNova")

    assert ler_chave(tmp_path / "chave_data_api.txt") == "AIzaNova"


def test_guardar_cliente_usa_um_nome_que_o_login_encontra(tmp_path: Path) -> None:
    segredos = _segredos(tmp_path)

    segredos.guardar_cliente(json.dumps({"installed": {"client_id": "a", "client_secret": "b"}}))

    assert segredos.quantos_clientes() == 1
    estado = ler_estado_da_configuracao(tmp_path, tmp_path / "chave_data_api.txt", tmp_path / "token.json")
    assert estado.clientes == 1


def test_quantos_clientes_conta_so_os_client_secret_json(tmp_path: Path) -> None:
    (tmp_path / "client_secret_1.json").write_text("{}", encoding="utf-8")
    (tmp_path / "client_secret_2.json").write_text("{}", encoding="utf-8")
    (tmp_path / "outro.json").write_text("{}", encoding="utf-8")

    assert _segredos(tmp_path).quantos_clientes() == 2


def test_arquivar_tira_o_client_do_caminho_sem_apagar(tmp_path: Path) -> None:
    antigo = tmp_path / "client_secret_antigo.json"
    antigo.write_text('{"installed": {}}', encoding="utf-8")
    segredos = _segredos(tmp_path)

    segredos.arquivar_clientes()

    assert segredos.quantos_clientes() == 0
    guardados = [p for p in tmp_path.iterdir() if p.name.startswith("client_secret_antigo")]
    assert len(guardados) == 1 and guardados[0].read_text(encoding="utf-8") == '{"installed": {}}'


def test_arquivar_duas_vezes_nao_sobrescreve_o_arquivo_anterior(tmp_path: Path) -> None:
    segredos = _segredos(tmp_path)
    for conteudo in ("primeiro", "segundo"):
        (tmp_path / "client_secret_x.json").write_text(conteudo, encoding="utf-8")
        segredos.arquivar_clientes()

    textos = sorted(p.read_text(encoding="utf-8") for p in tmp_path.iterdir())
    assert textos == ["primeiro", "segundo"]


def test_arquivar_sem_nenhum_client_nao_faz_nada(tmp_path: Path) -> None:
    _segredos(tmp_path).arquivar_clientes()

    assert list(tmp_path.iterdir()) == []
